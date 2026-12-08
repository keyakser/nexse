"""Import a prompt set authored by linguists (format: prompts/README.md).

Prompt sets are immutable once imported: importing the same variety+version
twice is refused. The file's SHA-256 is stored with the set.
"""

from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path
from typing import Any

import yaml
from django.core.files.base import ContentFile
from django.db import transaction

from nexse.core.models import Variety
from nexse.lib.textfold import nfc
from nexse.prompts.models import Concept, FreeSpeechTopic, PictureAsset, Prompt, PromptSet

OPEN_LICENSES = {"CC0-1.0", "CC-BY-4.0", "CC-BY-SA-4.0", "CC-BY-3.0", "CC-BY-SA-3.0", "PDM"}


class PromptImportError(ValueError):
    pass


def _texts(value: Any, field: str) -> dict[str, str]:
    if value in (None, ""):
        return {}
    if not isinstance(value, dict) or not all(isinstance(v, str) for v in value.values()):
        raise PromptImportError(f"{field} must be a mapping of language code to text")
    return {str(k): nfc(v) for k, v in value.items()}


def _load(path: Path) -> dict[str, Any]:
    raw = path.read_bytes()
    if path.suffix.lower() == ".csv":
        return _from_csv(raw.decode("utf-8"), path)
    data = yaml.safe_load(raw)
    if not isinstance(data, dict):
        raise PromptImportError("top level must be a mapping")
    return data


def _from_csv(text: str, path: Path) -> dict[str, Any]:
    """CSV variant: one prompt per row. Columns: code,type,text,concept,
    meaning_<lang>...,situation_<lang>...,tags (semicolon-separated).
    Variety and version come from the file name: <variety>/<version>.csv
    """
    prompts = []
    for row in csv.DictReader(io.StringIO(text)):
        p: dict[str, Any] = {
            "code": row.get("code", ""),
            "type": row.get("type", ""),
            "text": row.get("text", ""),
            "concept": row.get("concept") or None,
            "tags": [t for t in (row.get("tags") or "").split(";") if t],
        }
        for prefix in ("meaning", "situation"):
            p[prefix] = {k.split("_", 1)[1]: v for k, v in row.items() if k.startswith(prefix + "_") and v}
        prompts.append(p)
    return {"variety": path.parent.name, "version": path.stem, "prompts": prompts}


def _picture(base: Path, rel: str, licenses: dict[str, Any]) -> PictureAsset:
    info = licenses.get(rel)
    if not info or info.get("license") not in OPEN_LICENSES:
        raise PromptImportError(f"picture {rel} has no open licence in pictures/LICENSES.yaml")
    file = (base / rel).resolve()
    if base.resolve() not in file.parents or not file.exists():
        raise PromptImportError(f"picture {rel} not found")
    asset = PictureAsset(
        license=info["license"],
        author=info.get("author", ""),
        source_url=info.get("source", ""),
        alt_texts=_texts(info.get("alt"), "alt"),
    )
    asset.file.save(file.name, ContentFile(file.read_bytes()), save=False)
    asset.save()
    return asset


@transaction.atomic
def import_prompt_set(path: str | Path, activate: bool = False) -> PromptSet:
    path = Path(path)
    data = _load(path)
    try:
        variety = Variety.objects.get(code=data.get("variety"))
    except Variety.DoesNotExist as e:
        raise PromptImportError(f"unknown variety {data.get('variety')!r}") from e
    version = str(data.get("version") or "").strip()
    if not version:
        raise PromptImportError("version is required")
    if PromptSet.objects.filter(variety=variety, version=version).exists():
        raise PromptImportError(f"{variety.code} {version} already imported; publish a new version")

    prompts_root = path.parent.parent.parent if path.parent.parent.name == "sets" else path.parent
    lic_file = prompts_root / "pictures" / "LICENSES.yaml"
    licenses = yaml.safe_load(lic_file.read_text(encoding="utf-8")) if lic_file.exists() else {}

    pset = PromptSet.objects.create(
        variety=variety,
        version=version,
        status=PromptSet.Status.DRAFT,
        source_file=str(path.name),
        source_checksum_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        notes=str(data.get("notes") or ""),
    )
    concepts: dict[str, Concept] = {}
    for c in data.get("concepts") or []:
        code = str(c.get("code") or "").strip()
        if not code:
            raise PromptImportError("concept without code")
        concept, _ = Concept.objects.update_or_create(
            code=code,
            defaults={
                "descriptions": _texts(c.get("descriptions"), "descriptions"),
                "semantic_field": str(c.get("semantic_field") or ""),
            },
        )
        if c.get("picture"):
            concept.picture = _picture(prompts_root, c["picture"], licenses)
            concept.save(update_fields=["picture"])
        concepts[code] = concept
    for i, t in enumerate(data.get("free_speech_topics") or []):
        FreeSpeechTopic.objects.create(
            prompt_set=pset, code=str(t["code"]), position=i, texts=_texts(t.get("texts"), "texts")
        )
    seen: set[str] = set()
    for i, p in enumerate(data.get("prompts") or []):
        code = str(p.get("code") or "").strip()
        if not code or code in seen:
            raise PromptImportError(f"prompt {i + 1}: missing or duplicate code")
        seen.add(code)
        ptype = p.get("type")
        if ptype not in Prompt.Type.values:
            raise PromptImportError(f"{code}: type must be read or elicit")
        concept = None
        if p.get("concept"):
            concept = concepts.get(p["concept"]) or Concept.objects.filter(code=p["concept"]).first()
            if concept is None:
                raise PromptImportError(f"{code}: unknown concept {p['concept']}")
        prompt = Prompt(
            prompt_set=pset,
            code=code,
            type=ptype,
            position=i,
            text=nfc(str(p.get("text") or "")),
            concept=concept,
            picture=_picture(prompts_root, p["picture"], licenses) if p.get("picture") else None,
            meaning_texts=_texts(p.get("meaning"), "meaning"),
            situation_texts=_texts(p.get("situation"), "situation"),
            reader_notes=_texts(p.get("reader_notes"), "reader_notes"),
            tags=[str(t) for t in p.get("tags") or []],
            min_duration_ms=int(p.get("min_duration_ms") or 500),
            max_duration_ms=int(p.get("max_duration_ms") or 15000),
        )
        try:
            prompt.full_clean(exclude=["prompt_set"])
        except Exception as e:
            raise PromptImportError(f"{code}: {e}") from e
        prompt.save()
    if not seen:
        raise PromptImportError("no prompts in file")
    if activate:
        activate_set(pset)
    return pset


def activate_set(pset: PromptSet) -> None:
    PromptSet.objects.filter(variety=pset.variety, status=PromptSet.Status.ACTIVE).exclude(pk=pset.pk).update(
        status=PromptSet.Status.RETIRED
    )
    pset.status = PromptSet.Status.ACTIVE
    pset.save(update_fields=["status"])
