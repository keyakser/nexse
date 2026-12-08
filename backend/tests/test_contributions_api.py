"""Contributor flow API: consent, create, upload, audio pipeline, withdraw."""

import hashlib
import json

import pytest
from django.core import mail
from django.core.files.storage import storages
from django.test import Client

from nexse.contributions.models import Contributor, Recording, Suggestion, WithdrawalTombstone
from nexse.lib import tokens
from tests.conftest import contributor_payload, needs_ffmpeg, tone

pytestmark = pytest.mark.django_db


def post(c, url, data, key=None):
    headers = {"HTTP_AUTHORIZATION": f"Upload {key}"} if key else {}
    return c.post(url, json.dumps(data), content_type="application/json", **headers)


def create(c, prov, district=None, **kw):
    r = post(c, "/api/v1/contributions", contributor_payload(prov, district, **kw))
    assert r.status_code == 200, r.content
    return r.json()


def upload(c, key, data, body, chunk=400, **meta):
    r = post(
        c,
        "/api/v1/uploads",
        {"kind": "prompt", "size": len(body), "sha256": hashlib.sha256(body).hexdigest(), **meta},
        key,
    )
    assert r.status_code == 200, r.content
    uid = r.json()["upload"]
    for off in range(0, len(body), chunk):
        r = c.put(
            f"/api/v1/uploads/{uid}?offset={off}",
            body[off : off + chunk],
            content_type="application/octet-stream",
            HTTP_AUTHORIZATION=f"Upload {key}",
        )
        assert r.status_code == 200, r.content
    return uid


def test_consent_text_and_fallback():
    c = Client()
    r = c.get("/api/v1/consent?lang=tr").json()
    assert r["version"] == "0-draft" and r["language"] == "tr" and not r["fallback"]
    assert "{k}" not in r["text"] and "3" in r["text"]
    r = c.get("/api/v1/consent?lang=kmr").json()
    assert r["fallback"] and r["language"] == "en"


def test_map_consent_required(place):
    prov, _ = place
    r = post(Client(), "/api/v1/contributions", contributor_payload(prov, consent_map=False))
    assert r.status_code == 400 and r.json()["error"] == "consent_required"


@pytest.mark.parametrize(
    "override",
    [
        {"variety": "ckb"},  # not active yet
        {"province": "tr.nope"},
        {"country": "IQ"},  # province not in country
        {"district": "iq.x"},
        {"consent_version": "nope"},
        {"age_band": "12-15"},
        {"consent_language": "xx"},
        {"consent_dataset": "yes"},
    ],
)
def test_invalid_contributor_data(place, override):
    prov, _ = place
    r = post(Client(), "/api/v1/contributions", contributor_payload(prov, **override))
    assert r.status_code == 400


def test_create_stores_only_hashes_and_emails_once(place):
    prov, ds = place
    data = create(
        Client(),
        prov,
        ds[0],
        email="someone@example.org",
        locality_note="private place",
        age_band="70+",
        gender="prefer_not_to_say",
    )
    c = Contributor.objects.get()
    assert c.withdrawal_token_hash == tokens.hash_token(data["withdrawal_token"])
    assert data["withdrawal_token"] not in json.dumps(list(Contributor.objects.values()), default=str)
    assert "someone@example.org" not in json.dumps(list(Contributor.objects.values()), default=str)
    assert len(mail.outbox) == 1 and data["withdrawal_token"] in mail.outbox[0].body
    assert c.consent_dataset and not c.consent_training and c.consent_version.version == "0-draft"


def test_upload_rejects_non_audio_and_bad_auth(place, prompt_set):
    prov, _ = place
    _, read, _ = prompt_set
    c = Client()
    key = create(c, prov)["upload_key"]
    body = b"<html>not audio</html>" * 10
    r = post(
        c,
        "/api/v1/uploads",
        {
            "kind": "prompt",
            "prompt_id": read.id,
            "size": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
        },
        key,
    )
    uid = r.json()["upload"]
    r = c.put(
        f"/api/v1/uploads/{uid}?offset=0",
        body,
        content_type="application/octet-stream",
        HTTP_AUTHORIZATION=f"Upload {key}",
    )
    assert r.status_code == 415
    assert post(c, "/api/v1/uploads", {"kind": "prompt"}, "nexse-w1-" + "x" * 40).status_code == 401
    assert post(c, "/api/v1/uploads", {"kind": "prompt"}).status_code == 401
    too_big = {"kind": "free_speech", "size": 10**9, "sha256": "0" * 64}
    assert post(c, "/api/v1/uploads", too_big, key).status_code == 413


@needs_ffmpeg
def test_upload_resume_process_and_withdraw(place, prompt_set, tmp_path, django_capture_on_commit_callbacks):
    prov, ds = place
    _, read, _ = prompt_set
    c = Client()
    created = create(c, prov, ds[0])
    key = created["upload_key"]
    body = tone(tmp_path / "t.webm")
    # Start, send half, "lose connection", ask for offset, resume.
    r = post(
        c,
        "/api/v1/uploads",
        {
            "kind": "prompt",
            "prompt_id": read.id,
            "size": len(body),
            "sha256": hashlib.sha256(body).hexdigest(),
            "local_written_form": "  DEMO_FORM_A  ",
            "is_local_alternative": True,
        },
        key,
    )
    uid = r.json()["upload"]
    half = 1000
    c.put(
        f"/api/v1/uploads/{uid}?offset=0",
        body[:half],
        content_type="application/octet-stream",
        HTTP_AUTHORIZATION=f"Upload {key}",
    )
    status = c.get(f"/api/v1/uploads/{uid}", HTTP_AUTHORIZATION=f"Upload {key}").json()
    assert status["offset"] == half and not status["complete"]
    wrong = c.put(
        f"/api/v1/uploads/{uid}?offset=0",
        body[:10],
        content_type="application/octet-stream",
        HTTP_AUTHORIZATION=f"Upload {key}",
    )
    assert wrong.status_code == 409
    c.put(
        f"/api/v1/uploads/{uid}?offset={half}",
        body[half:],
        content_type="application/octet-stream",
        HTTP_AUTHORIZATION=f"Upload {key}",
    )
    with django_capture_on_commit_callbacks(execute=True):
        r = post(c, f"/api/v1/uploads/{uid}/complete", {}, key)
    assert r.status_code == 200, r.content
    rec = Recording.objects.get()
    assert rec.local_written_form == "DEMO_FORM_A" and rec.is_local_alternative
    assert rec.status == "pending"
    assert 1300 <= rec.duration_ms <= 1700 and rec.sample_rate == 48000
    st = storages["audio"]
    for k in (rec.original_key, rec.stream_key, rec.dataset_key):
        assert st.exists(k)
    assert not rec.original_key.startswith("incoming/")
    with st.open(rec.original_key) as f:
        assert b"SECRET-TITLE" not in f.read()  # metadata stripped
    # Completing twice is idempotent.
    assert post(c, f"/api/v1/uploads/{uid}/complete", {}, key).json()["recording"] == str(rec.id)

    # Suggestion
    r = post(c, "/api/v1/suggestions", {"text": "DEMO_SUGGESTION"}, key)
    assert r.status_code == 200 and Suggestion.objects.count() == 1

    # Withdraw: everything gone, tombstone kept, token single-use.
    keys = [rec.original_key, rec.stream_key, rec.dataset_key]
    r = post(c, "/api/v1/withdraw", {"token": created["withdrawal_token"]})
    assert r.json() == {"deleted_recordings": 1}
    assert not Contributor.objects.exists() and not Recording.objects.exists()
    assert not Suggestion.objects.exists()
    assert WithdrawalTombstone.objects.filter(recording_id=rec.id).exists()
    assert not any(st.exists(k) for k in keys)
    assert post(c, "/api/v1/withdraw", {"token": created["withdrawal_token"]}).status_code == 404


def test_checksum_mismatch_resets_upload(place, prompt_set, tmp_path):
    prov, _ = place
    _, read, _ = prompt_set
    c = Client()
    key = create(c, prov)["upload_key"]
    body = b"OggS" + b"\0" * 500
    r = post(
        c,
        "/api/v1/uploads",
        {"kind": "prompt", "prompt_id": read.id, "size": len(body), "sha256": "a" * 64},
        key,
    )
    uid = r.json()["upload"]
    c.put(
        f"/api/v1/uploads/{uid}?offset=0",
        body,
        content_type="application/octet-stream",
        HTTP_AUTHORIZATION=f"Upload {key}",
    )
    r = post(c, f"/api/v1/uploads/{uid}/complete", {}, key)
    assert r.status_code == 422
    assert c.get(f"/api/v1/uploads/{uid}", HTTP_AUTHORIZATION=f"Upload {key}").json()["offset"] == 0


def test_spoken_consent_only_in_assisted_mode(place):
    prov, _ = place
    c = Client()
    key = create(c, prov)["upload_key"]
    r = post(c, "/api/v1/uploads", {"kind": "spoken_consent", "size": 10, "sha256": "a" * 64}, key)
    assert r.status_code == 400
    key2 = create(c, prov, assisted=True)["upload_key"]
    r = post(c, "/api/v1/uploads", {"kind": "spoken_consent", "size": 10, "sha256": "a" * 64}, key2)
    assert r.status_code == 200


def test_prompt_session_mixes_types(prompt_set):
    r = Client().get("/api/v1/prompts/session?variety=kmr&n=2").json()
    assert {p["type"] for p in r["prompts"]} == {"read", "elicit"}
    assert Client().get("/api/v1/prompts/session?variety=ckb").status_code == 404


def test_withdraw_rejects_garbage():
    assert post(Client(), "/api/v1/withdraw", {"token": "abc"}).status_code == 404
    assert post(Client(), "/api/v1/withdraw", {}).status_code == 400


def test_cleanup_uploads(place, prompt_set):
    import datetime

    from django.core.management import call_command
    from django.utils import timezone

    from nexse.contributions.models import UploadSession

    prov, ds = place
    c = Client()
    created = create(c, prov, ds[0])
    r = post(
        c, "/api/v1/uploads", {"kind": "free_speech", "size": 10, "sha256": "a" * 64}, created["upload_key"]
    )
    assert r.status_code == 200
    old = timezone.now() - datetime.timedelta(days=10)
    UploadSession.objects.update(created_at=old)
    Contributor.objects.update(upload_key_expires_at=old)
    call_command("cleanup_uploads")
    assert UploadSession.objects.count() == 0
    assert Contributor.objects.get().upload_key_hash is None
    assert (
        post(
            c,
            "/api/v1/uploads",
            {"kind": "free_speech", "size": 1, "sha256": "a" * 64},
            created["upload_key"],
        ).status_code
        == 401
    )
