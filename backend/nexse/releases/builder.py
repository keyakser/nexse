"""Build a versioned, checksummed dataset release.

What goes in (all of these must hold for a recording):
* status approved, kind prompt or free speech (never spoken consent);
* the contributor consented to the dataset (consent b);
* the k-anonymity rule, recomputed over the *released* contributors only:
  below-threshold districts are generalised to the province, below-threshold
  provinces are left out;
* the processed 16 kHz FLAC exists.

What never goes in: pseudonyms, age, gender, locality notes, own speech
labels, residence country, consent dates, internal ids of contributors,
moderator-hidden written forms. Speaker ids (``client_id``) are HMACs with a
random per-release salt that is not stored, so they cannot be linked across
releases or back to the database.
"""

from __future__ import annotations

import csv
import datetime
import hashlib
import hmac
import json
import secrets
import shutil
import tarfile
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from django.conf import settings
from django.db.models import Count, Q

from nexse.contributions import disclosure
from nexse.contributions.models import Recording, WithdrawalTombstone
from nexse.contributions.services import audio_storage
from nexse.gazetteer.models import GazetteerSource, GazetteerVersion
from nexse.lib.kanon import HIDDEN, PROVINCE, Placement, disclose_all
from nexse.prompts.models import PromptSet
from nexse.releases.models import Release
from nexse.validation.models import Review, Transcript, VariationTag

MANIFEST_FIELDS = [
    "recording_id",
    "path",
    "client_id",
    "variety",
    "country",
    "province_id",
    "province_name",
    "district_id",
    "district_name",
    "location_level",
    "kind",
    "prompt_code",
    "prompt_type",
    "prompt_text",
    "free_speech_topic",
    "is_local_alternative",
    "written_form",
    "written_script",
    "transcript",
    "standard_equivalent",
    "gloss",
    "variation_tags",
    "variant_group",
    "variant_form",
    "duration_ms",
    "sample_rate",
    "consent_training",
]
CV_FIELDS = [
    "client_id",
    "path",
    "sentence",
    "up_votes",
    "down_votes",
    "age",
    "gender",
    "accents",
    "variant",
    "locale",
    "segment",
]


class ReleaseError(RuntimeError):
    pass


@dataclass
class Result:
    path: Path
    release: Release | None
    counts: dict[str, Any] = field(default_factory=dict)


def _name(unit: Any) -> str:
    return (unit.official_name or unit.official_name_latin) if unit else ""


def _client_id(salt: bytes, contributor_id: Any) -> str:
    return hmac.new(salt, str(contributor_id).encode(), hashlib.sha256).hexdigest()[:32]


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _tsv(path: Path, fields: list[str], rows: list[dict[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, delimiter="\t", lineterminator="\n", extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: str(v).replace("\t", " ").replace("\n", " ") for k, v in r.items()})


def candidates() -> list[Recording]:
    tomb = WithdrawalTombstone.objects.values("recording_id")
    return list(
        Recording.objects.filter(
            status=Recording.Status.APPROVED,
            kind__in=(Recording.Kind.PROMPT, Recording.Kind.FREE_SPEECH),
            contributor__consent_dataset=True,
        )
        .exclude(dataset_key="")
        .exclude(id__in=tomb)
        .select_related(
            "contributor__variety",
            "contributor__province",
            "contributor__district",
            "prompt",
            "variant_group",
        )
        .order_by("created_at", "id")
    )


def build(
    version: str,
    out_dir: Path,
    *,
    include_audio: bool = True,
    archive: bool = False,
    dry_run: bool = False,
    released_on: datetime.date | None = None,
    changelog: str = "",
) -> Result:
    if Release.objects.filter(version=version).exists():
        raise ReleaseError(f"release {version} already exists")
    released_on = released_on or datetime.date.today()
    k = disclosure.k()
    recs = candidates()
    placements = {
        r.contributor_id: Placement(r.contributor_id, r.contributor.province_id, r.contributor.district_id)
        for r in recs
    }
    levels = disclose_all(placements.values(), k)
    recs = [r for r in recs if levels[r.contributor_id].level != HIDDEN]
    ids = [r.id for r in recs]

    texts: dict[Any, dict[str, str]] = defaultdict(dict)
    for t in Transcript.objects.filter(recording_id__in=ids).order_by(
        "recording", "kind", "language", "version"
    ):
        texts[t.recording_id][t.kind] = t.text
    tags: dict[Any, set[str]] = defaultdict(set)
    for rid, typ in VariationTag.objects.filter(recording_id__in=ids, is_retracted=False).values_list(
        "recording_id", "type"
    ):
        tags[rid].add(typ)
    votes = {
        row["recording_id"]: row
        for row in Review.objects.filter(recording_id__in=ids)
        .values("recording_id")
        .annotate(
            up=Count("id", filter=Q(decision=Review.Decision.APPROVE)),
            down=Count("id", filter=Q(decision=Review.Decision.REJECT)),
        )
    }

    salt = secrets.token_bytes(32)  # never stored: ids are not linkable across releases
    root = out_dir / f"nexse-{version}"
    if root.exists():
        raise ReleaseError(f"{root} already exists")
    rows = []
    for r in recs:
        c = r.contributor
        d = levels[c.id]
        generalised = d.level == PROVINCE
        hidden_form = r.local_written_form_flagged
        rows.append(
            {
                "recording_id": r.id,
                "path": f"audio/{r.id}.flac",
                "client_id": _client_id(salt, c.id),
                "variety": c.variety.code,
                "country": c.country_id,
                "province_id": c.province_id,
                "province_name": _name(c.province),
                "district_id": "" if generalised else (c.district_id or ""),
                "district_name": "" if generalised else _name(c.district),
                "location_level": d.level,
                "kind": r.kind,
                "prompt_code": r.prompt.code if r.prompt else "",
                "prompt_type": r.prompt.type if r.prompt else "",
                "prompt_text": r.prompt.text if r.prompt else "",
                "free_speech_topic": r.free_speech_topic,
                "is_local_alternative": int(r.is_local_alternative),
                "written_form": "" if hidden_form else r.local_written_form,
                "written_script": "" if hidden_form else r.local_written_script,
                "transcript": texts[r.id].get(Transcript.Kind.TRANSCRIPT, ""),
                "standard_equivalent": texts[r.id].get(Transcript.Kind.STANDARD, ""),
                "gloss": texts[r.id].get(Transcript.Kind.GLOSS, ""),
                "variation_tags": ",".join(sorted(tags[r.id])),
                "variant_group": r.variant_group.label if r.variant_group else "",
                "variant_form": r.variant_group.representative_form if r.variant_group else "",
                "duration_ms": r.duration_ms or "",
                "sample_rate": r.sample_rate or 16000,
                "consent_training": int(c.consent_training),
                "_up": votes.get(r.id, {}).get("up", 0),
                "_down": votes.get(r.id, {}).get("down", 0),
                "_key": r.dataset_key,
            }
        )

    previous = Release.objects.order_by("-created_at").first()
    tombs = WithdrawalTombstone.objects.all()
    if previous:
        tombs = tombs.filter(withdrawn_at__gt=previous.created_at)
    counts: dict[str, Any] = {
        "recordings": len(rows),
        "speakers": len({r["client_id"] for r in rows}),
        "hours": round(sum(int(r["duration_ms"] or 0) for r in rows) / 3_600_000, 3),
        "by_variety": dict(Counter(r["variety"] for r in rows)),
        "by_country": dict(Counter(r["country"] for r in rows)),
        "by_level": dict(Counter(r["location_level"] for r in rows)),
        "training_consent": sum(int(r["consent_training"]) for r in rows),
        "withheld_below_k": len(placements) - len({r.contributor_id for r in recs}),
    }
    if dry_run:
        return Result(root, None, counts)

    (root / "audio").mkdir(parents=True)
    storage = audio_storage()
    if include_audio:
        for r in rows:
            with storage.open(r["_key"], "rb") as src, (root / r["path"]).open("wb") as dst:
                shutil.copyfileobj(src, dst)
    _tsv(root / "manifest.tsv", MANIFEST_FIELDS, rows)
    training = [r for r in rows if r["consent_training"] == 1]
    _tsv(
        root / "training_manifest.tsv",
        ["path", "client_id", "variety", "sentence"],
        [r | {"sentence": r["transcript"] or r["prompt_text"]} for r in training],
    )
    _tsv(
        root / "cv_validated.tsv",
        CV_FIELDS,
        [
            {
                "client_id": r["client_id"],
                "path": r["path"],
                "sentence": r["transcript"] or r["prompt_text"],
                "up_votes": r["_up"],
                "down_votes": r["_down"],
                "age": "",
                "gender": "",
                "accents": "",
                "variant": r["variety"],
                "locale": r["variety"],
                "segment": "",
            }
            for r in training
            if (r["transcript"] or r["prompt_text"])
        ],
    )
    atlas: Counter[tuple[str, str, str, str, str]] = Counter()
    for r in rows:
        if r["prompt_code"]:
            unit = r["district_id"] or r["province_id"]
            atlas[(r["prompt_code"], r["variant_group"], r["variant_form"], unit, r["location_level"])] += 1
    _tsv(
        root / "word_atlas.tsv",
        ["prompt_code", "variant_group", "variant_form", "unit_id", "level", "recordings"],
        [
            dict(zip(["prompt_code", "variant_group", "variant_form", "unit_id", "level"], key, strict=True))
            | {"recordings": n}
            for key, n in sorted(atlas.items())
        ],
    )

    gaz = GazetteerVersion.objects.order_by("-created_at").first()
    meta = {
        "name": "Nexşe",
        "version": version,
        "released_on": released_on.isoformat(),
        "license": settings.NEXSE["DATASET_LICENSE"],
        "operator": settings.NEXSE["OPERATOR_NAME"],
        "contact": settings.NEXSE["CONTACT_EMAIL"],
        "k_min_contributors": k,
        "counts": counts,
        "withdrawals_excluded_since_previous_release": tombs.count(),
        "previous_release": previous.version if previous else None,
        "gazetteer_version": gaz.version if gaz else None,
        "gazetteer_sources": [
            {"name": s.name, "license": s.license}
            for s in GazetteerSource.objects.filter(gazetteer_version=gaz)
        ]
        if gaz
        else [],
        "prompt_sets": [
            f"{p.variety.code} {p.version}"
            for p in PromptSet.objects.filter(prompts__recording__id__in=ids)
            .distinct()
            .select_related("variety")
        ],
        "audio": "FLAC, 16 kHz, mono, 16-bit" if include_audio else "not included in this build",
    }
    (root / "metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    (root / "DATASHEET.md").write_text(datasheet(meta), encoding="utf-8")
    legal = Path(settings.REPO_DIR) / "docs" / "CC-BY-SA-4.0-legalcode.txt"
    if settings.NEXSE["DATASET_LICENSE"] == "CC-BY-SA-4.0" and legal.exists():
        shutil.copy(legal, root / "LICENSE.txt")

    files = sorted(p for p in root.rglob("*") if p.is_file())
    sums = "".join(f"{_sha256(p)}  {p.relative_to(root)}\n" for p in files)
    (root / "CHECKSUMS.sha256").write_text(sums, encoding="utf-8")
    checksum = hashlib.sha256(sums.encode()).hexdigest()
    path = root
    if archive:
        path = out_dir / f"nexse-{version}.tar.gz"
        with tarfile.open(path, "w:gz") as tar:
            tar.add(root, arcname=root.name)
        checksum = _sha256(path)

    release = Release.objects.create(
        version=version,
        released_on=released_on,
        license=settings.NEXSE["DATASET_LICENSE"],
        counts=counts,
        checksum_sha256=checksum,
        withdrawals_excluded=tombs.count(),
        changelog=changelog,
    )
    return Result(path, release, counts)


def datasheet(meta: dict[str, Any]) -> str:
    c = meta["counts"]
    k = meta["k_min_contributors"]
    withdrawn = meta["withdrawals_excluded_since_previous_release"]
    sources = (
        "\n".join(f"* {s['name']} ({s['license']})" for s in meta["gazetteer_sources"])
        or "* see docs/geography.md"
    )
    by_variety = ", ".join(f"{k}: {v}" for k, v in sorted(c["by_variety"].items())) or "none"
    by_country = ", ".join(f"{k}: {v}" for k, v in sorted(c["by_country"].items())) or "none"
    return f"""# Datasheet: Nexşe {meta["version"]}

Released {meta["released_on"]} by {meta["operator"]} ({meta["contact"]}).
Licence: **{meta["license"]}** (see LICENSE.txt).

## Motivation
Nexşe is a community-made voice map of Kurdish varieties. Speakers record the
same prompts in their own local speech so that variation can be heard and
studied. Nobody was paid; the data is not sold.

## Composition
* Recordings: {c["recordings"]} ({c["hours"]} hours), speakers: {c["speakers"]}
* By variety: {by_variety}
* By country: {by_country}
* Location precision: {c["by_level"]}
* Recordings whose speakers allowed model training: {c["training_consent"]}
* Speakers withheld (area had fewer than {k} released speakers): {c["withheld_below_k"]}

Each row of `manifest.tsv` is one recording with its prompt, the speaker's own
written form (if any), validator transcripts/standard equivalents/glosses,
variation tags and the linguist-assigned variant group. Prompt sets:
{", ".join(meta["prompt_sets"]) or "none"}.

`client_id` identifies a speaker within this release only (salted hash; the salt
was discarded). It cannot be linked to other releases.

Files: `audio/*.flac` ({meta["audio"]}), `manifest.tsv`,
`training_manifest.tsv` (only speakers who allowed training), `cv_validated.tsv`
(Common Voice-compatible columns, same subset), `word_atlas.tsv`,
`metadata.json`, `CHECKSUMS.sha256`.

## Collection process
Volunteers recorded in a browser after reading a consent text and choosing,
separately, whether their recordings may appear on the map (required), in this
dataset, and in model training. Locations are the place the speech comes from,
chosen by the speaker from official administrative units; no GPS, no IP
addresses. Every recording was approved by two independent validators.

## Privacy protections
* Districts are given only where at least {meta["k_min_contributors"]} released speakers come from;
  otherwise the district field is empty and only the province is given.
* No names, ages, genders, villages, contact details or free-text labels.
* Written forms that moderators found to contain personal data are removed.
* Withdrawn recordings are excluded ({withdrawn} since the previous release).
  Copies of earlier releases that were already downloaded cannot be recalled;
  please always use the latest release.

## Uses
Suitable: dialectology, language documentation, teaching, speech technology
for Kurdish (training only on `training_manifest.tsv`).
Not permitted by the contributors' consent: training on recordings outside
`training_manifest.tsv`. Do not attempt to identify speakers.

## Geography sources
{sources}
Gazetteer version: {meta["gazetteer_version"]}.

## Maintenance
Releases are versioned; each lists recordings withdrawn since the previous one.
Report problems to {meta["contact"]}.
"""
