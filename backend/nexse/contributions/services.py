"""Contributor lifecycle: create, upload, withdraw.

Consent and withdrawal rules live here and in nexse.lib (tokens, kanon).
"""

from __future__ import annotations

import datetime
import hashlib
import logging
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.files.storage import storages
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from nexse.contributions import disclosure
from nexse.contributions.models import (
    AgeBand,
    Contributor,
    Recording,
    Suggestion,
    UploadSession,
    WithdrawalTombstone,
)
from nexse.core.api import ApiError, req_bool, req_str
from nexse.core.models import AuditLog, ConsentVersion, Variety
from nexse.gazetteer.models import Country, District, Province
from nexse.lib import tokens
from nexse.lib.audiocheck import EXTENSIONS, sniff
from nexse.lib.scripts import SCRIPT_CHOICES, detect_script
from nexse.lib.textfold import nfc
from nexse.prompts.models import Prompt

log = logging.getLogger(__name__)

UI_LANGS = {code for code, _ in settings.LANGUAGES}
SCRIPTS = {code for code, _ in SCRIPT_CHOICES}


def audio_storage():  # type: ignore[no-untyped-def]
    return storages["audio"]


# --- creating a contributor ---------------------------------------------------


def create_contributor(data: dict[str, Any]) -> tuple[Contributor, str, str]:
    """Validate the contributor form and consent; return (contributor, upload_key, token)."""
    if data.get("consent_map") is not True:
        raise ApiError("consent to publish on the map is required", code="consent_required")
    try:
        consent = ConsentVersion.objects.get(version=req_str(data, "consent_version", required=True))
    except ConsentVersion.DoesNotExist as e:
        raise ApiError("unknown consent version") from e
    if not consent.is_current:
        raise ApiError("this consent version is no longer current; please reload", code="consent_outdated")
    lang = req_str(data, "consent_language", 8, required=True)
    if lang not in UI_LANGS:
        raise ApiError("unknown consent language")

    try:
        variety = Variety.objects.get(code=req_str(data, "variety", required=True), is_active=True)
        country = Country.objects.get(code=req_str(data, "country", 2, required=True).upper(), is_active=True)
        province = Province.objects.get(
            id=req_str(data, "province", 64, required=True), country=country, superseded_in__isnull=True
        )
    except (Variety.DoesNotExist, Country.DoesNotExist, Province.DoesNotExist) as e:
        raise ApiError("unknown variety, country or province") from e
    district = None
    if district_id := req_str(data, "district", 64):
        try:
            district = District.objects.get(id=district_id, province=province, superseded_in__isnull=True)
        except District.DoesNotExist as e:
            raise ApiError("district does not belong to this province") from e

    age_band = req_str(data, "age_band", 8)
    if age_band and age_band not in AgeBand.values:
        raise ApiError("unknown age band")
    residence = req_str(data, "residence_country", 2).upper()
    if residence and not residence.isalpha():
        raise ApiError("residence_country must be an ISO country code")

    token = tokens.new_token()
    upload_key = tokens.new_token()
    contributor = Contributor.objects.create(
        pseudonym=nfc(req_str(data, "pseudonym", 64)),
        age_band=age_band,
        gender=nfc(req_str(data, "gender", 64)),
        variety=variety,
        local_speech_label=nfc(req_str(data, "local_speech_label", 200)),
        country=country,
        province=province,
        district=district,
        private_locality_note=nfc(req_str(data, "locality_note", 200)),
        residence_country=residence,
        consent_version=consent,
        consent_language=lang,
        consent_publish_map=True,
        consent_dataset=req_bool(data, "consent_dataset"),
        consent_training=req_bool(data, "consent_training"),
        assisted=req_bool(data, "assisted"),
        withdrawal_token_hash=tokens.hash_token(token),
        upload_key_hash=tokens.hash_token(upload_key),
        upload_key_expires_at=timezone.now() + datetime.timedelta(days=settings.AUDIO["UPLOAD_KEY_DAYS"]),
    )
    if email := req_str(data, "email", 254):
        send_withdrawal_email(email, token, lang)  # address is not stored anywhere
    return contributor, upload_key, token


def send_withdrawal_email(email: str, token: str, lang: str) -> None:
    if "@" not in email or not settings.EMAIL_ENABLED:
        return
    subject = {"tr": "Nexşe: geri çekme bağlantınız"}.get(lang, "Nexşe: your withdrawal link")
    body = {
        "tr": "Kayıtlarınızı istediğiniz zaman geri çekmek için bu kodu saklayın:\n\n{t}\n\n"
        "Bu e-posta adresi kaydedilmedi.",
    }.get(
        lang, "Keep this code to withdraw your recordings at any time:\n\n{t}\n\nThis address was not stored."
    )
    try:
        send_mail(subject, body.format(t=token), None, [email])
    except Exception:  # noqa: BLE001 - never fail the submission because of email
        log.warning("withdrawal email could not be sent")


def contributor_from_upload_key(key: str) -> Contributor:
    if not tokens.looks_valid(key):
        raise ApiError("invalid upload key", 401, "unauthorized")
    try:
        c = Contributor.objects.get(upload_key_hash=tokens.hash_token(key))
    except Contributor.DoesNotExist as e:
        raise ApiError("invalid upload key", 401, "unauthorized") from e
    if not c.upload_key_expires_at or c.upload_key_expires_at < timezone.now():
        raise ApiError("upload key expired", 401, "expired")
    return c


# --- resumable upload ---------------------------------------------------------


def _tmp_path(upload: UploadSession) -> Path:
    settings.UPLOAD_TMP_DIR.mkdir(parents=True, exist_ok=True)
    return settings.UPLOAD_TMP_DIR / f"{upload.id}.part"


def start_upload(contributor: Contributor, data: dict[str, Any]) -> UploadSession:
    kind = req_str(data, "kind", 16, required=True)
    if kind not in UploadSession.Kind.values:
        raise ApiError("unknown upload kind")
    size = data.get("size")
    if not isinstance(size, int) or not 0 < size <= settings.AUDIO["MAX_UPLOAD_BYTES"]:
        raise ApiError("invalid size", 413 if isinstance(size, int) and size > 0 else 400)
    sha = req_str(data, "sha256", 64, required=True).lower()
    if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
        raise ApiError("invalid sha256")

    meta: dict[str, Any] = {}
    if kind == UploadSession.Kind.PROMPT:
        try:
            prompt = Prompt.objects.get(id=data.get("prompt_id"), prompt_set__variety=contributor.variety)
        except (Prompt.DoesNotExist, ValueError, TypeError) as e:
            raise ApiError("unknown prompt") from e
        meta["prompt_id"] = prompt.id
        meta["is_local_alternative"] = req_bool(data, "is_local_alternative")
    if kind == UploadSession.Kind.FREE_SPEECH:
        meta["free_speech_topic"] = req_str(data, "free_speech_topic", 64)
    if kind in (UploadSession.Kind.PROMPT, UploadSession.Kind.FREE_SPEECH):
        form = nfc(req_str(data, "local_written_form", 2000))
        script = req_str(data, "local_written_script", 8) or detect_script(form)
        if script and script not in SCRIPTS:
            raise ApiError("unknown script")
        meta["local_written_form"] = form
        meta["local_written_script"] = script
    if kind == UploadSession.Kind.SPOKEN_CONSENT and not contributor.assisted:
        raise ApiError("spoken consent is only for assisted mode")
    if contributor.uploads.count() >= 200:
        raise ApiError("too many uploads for one session", 429, "rate_limited")
    return UploadSession.objects.create(contributor=contributor, kind=kind, meta=meta, size=size, sha256=sha)


def write_chunk(upload: UploadSession, offset: int, chunk: bytes) -> int:
    if upload.completed_at:
        return upload.received
    if offset != upload.received:
        raise ApiError(f"expected offset {upload.received}", 409, "offset_mismatch")
    if not chunk or len(chunk) > settings.AUDIO["CHUNK_BYTES"]:
        raise ApiError("invalid chunk size", 413)
    if upload.received + len(chunk) > upload.size:
        raise ApiError("chunk exceeds declared size", 413)
    if offset == 0 and sniff(chunk[:16]) is None:
        raise ApiError("not a supported audio file", 415, "unsupported_media")
    path = _tmp_path(upload)
    with path.open("ab" if offset else "wb") as f:
        f.write(chunk)
    upload.received += len(chunk)
    upload.save(update_fields=["received"])
    return upload.received


def complete_upload(upload: UploadSession) -> dict[str, Any]:
    if upload.completed_at:
        return {"recording": str(upload.recording_id) if upload.recording_id else None}
    if upload.received != upload.size:
        raise ApiError("upload incomplete", 409, "incomplete")
    path = _tmp_path(upload)
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != upload.sha256:
        # Start over: the client re-sends from offset 0.
        path.unlink(missing_ok=True)
        UploadSession.objects.filter(pk=upload.pk).update(received=0)
        raise ApiError("checksum mismatch, please upload again", 422, "checksum")
    container = sniff(data[:16])
    if container is None:
        raise ApiError("not a supported audio file", 415, "unsupported_media")
    result = _finalize(upload, data, container)
    path.unlink(missing_ok=True)
    return result


@transaction.atomic
def _finalize(upload: UploadSession, data: bytes, container: str) -> dict[str, Any]:
    upload = UploadSession.objects.select_for_update().get(pk=upload.pk)
    if upload.completed_at:  # completed concurrently
        return {"recording": str(upload.recording_id) if upload.recording_id else None}
    result: dict[str, Any] = {"recording": None}
    if upload.kind == UploadSession.Kind.SUGGESTION:
        key = f"suggestions/{upload.id}.{EXTENSIONS[container]}"
        upload.meta["audio_key"] = audio_storage().save(key, ContentFile(data))
    else:
        rec = Recording.objects.create(
            contributor=upload.contributor,
            kind=upload.kind,
            prompt_id=upload.meta.get("prompt_id"),
            is_local_alternative=upload.meta.get("is_local_alternative", False),
            free_speech_topic=upload.meta.get("free_speech_topic", ""),
            local_written_form=upload.meta.get("local_written_form", ""),
            local_written_script=upload.meta.get("local_written_script", ""),
        )
        rec.original_key = audio_storage().save(
            f"incoming/{rec.id}.{EXTENSIONS[container]}", ContentFile(data)
        )
        rec.save(update_fields=["original_key"])
        upload.recording = rec
        result["recording"] = str(rec.id)
        from nexse.contributions.tasks import process_recording

        transaction.on_commit(lambda: process_recording.delay(str(rec.id)))
    upload.completed_at = timezone.now()
    upload.save(update_fields=["completed_at", "recording", "meta"])
    return result


def create_suggestion(contributor: Contributor, data: dict[str, Any]) -> Suggestion:
    text = nfc(req_str(data, "text", 2000, required=True))
    audio_key = ""
    if upload_id := req_str(data, "upload_id", 64):
        try:
            up = contributor.uploads.get(id=upload_id, kind=UploadSession.Kind.SUGGESTION)
        except (UploadSession.DoesNotExist, ValueError) as e:
            raise ApiError("unknown upload") from e
        audio_key = up.meta.get("audio_key", "")
    if contributor.suggestions.count() >= 50:
        raise ApiError("too many suggestions", 429, "rate_limited")
    return Suggestion.objects.create(contributor=contributor, text=text, audio_key=audio_key)


# --- withdrawal ---------------------------------------------------------------


def withdraw(token: str) -> int:
    """Delete a contributor and everything they uploaded. Returns #recordings."""
    if not tokens.looks_valid(token):
        raise ApiError("this withdrawal code is not valid", 404, "not_found")
    try:
        c = Contributor.objects.get(withdrawal_token_hash=tokens.hash_token(token))
    except Contributor.DoesNotExist as e:
        raise ApiError("this withdrawal code is not valid or was already used", 404, "not_found") from e
    return delete_contributor(c)


def delete_contributor(c: Contributor, actor: Any = None, action: str = "withdrawal") -> int:
    """Delete a contributor, their recordings and audio; leave tombstones.

    Used by token withdrawal and by operators acting on a verified erasure
    request (``actor`` set, ``action="erasure_request"``).
    """
    storage = audio_storage()
    keys: list[str] = []
    with transaction.atomic():
        recs = list(c.recordings.all())
        for r in recs:
            keys += [k for k in (r.original_key, r.stream_key, r.dataset_key) if k]
        keys += [s.audio_key for s in c.suggestions.all() if s.audio_key]
        WithdrawalTombstone.objects.bulk_create(
            [WithdrawalTombstone(recording_id=r.id) for r in recs], ignore_conflicts=True
        )
        for up in c.uploads.all():
            _tmp_path(up).unlink(missing_ok=True)
        had_approved = any(r.status == Recording.Status.APPROVED for r in recs)
        c.delete()
        AuditLog.objects.create(
            actor=actor, action=action, object_type="contributor", details={"recordings": len(recs)}
        )
        if had_approved:
            disclosure.recompute()
    for key in keys:
        try:
            storage.delete(key)
        except Exception:  # noqa: BLE001 - keep deleting the rest
            log.error("could not delete an audio object during withdrawal")
    return len(recs)
