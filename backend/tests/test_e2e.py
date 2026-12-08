"""End-to-end: record -> upload -> two reviews -> map -> withdraw -> not in release.

Runs through the public HTTP API and the reviewer pages, with the real audio
pipeline (Celery eager, ffmpeg) on synthetic tones.
"""

import csv
import json

import pytest
from django.test import Client

from nexse.contributions.models import Recording
from nexse.releases.builder import build
from tests.conftest import needs_ffmpeg, tone
from tests.factories import user
from tests.test_contributions_api import create, post, upload

pytestmark = pytest.mark.django_db


@needs_ffmpeg
def test_full_lifecycle(place, prompt_set, tmp_path, django_capture_on_commit_callbacks):
    prov, ds = place
    _, read, _ = prompt_set
    public = Client()

    # 1. Four speakers from the same district record one prompt each.
    speakers = []
    for i in range(4):
        created = create(public, prov, ds[0])
        body = tone(tmp_path / f"s{i}.webm", freq=300 + 40 * i)
        uid = upload(
            public,
            created["upload_key"],
            {},
            body,
            chunk=2048,
            prompt_id=read.id,
            local_written_form=f"DEMO_FORM_{i}",
        )
        with django_capture_on_commit_callbacks(execute=True):
            done = post(public, f"/api/v1/uploads/{uid}/complete", {}, created["upload_key"])
        assert done.status_code == 200, done.content
        speakers.append({**created, "recording": done.json()["recording"]})
    assert Recording.objects.filter(status="pending").exclude(stream_key="").count() == 4

    # Nothing is public before review.
    assert public.get(f"/api/v1/map/units/{ds[0].id}").status_code == 404
    assert public.get(f"/api/v1/audio/{speakers[0]['recording']}").status_code == 404

    # 2. Two independent validators approve everything through the review page.
    for name in ("val-a", "val-b"):
        reviewer = Client()
        reviewer.force_login(user(name, "validator"))
        for _ in range(4):
            page = reviewer.get("/validate/review/").content.decode()
            rec_id = next(s["recording"] for s in speakers if s["recording"] in page)
            with django_capture_on_commit_callbacks(execute=True):
                reviewer.post("/validate/review/", {"recording": rec_id, "decision": "approve"})
    assert Recording.objects.filter(status="approved").count() == 4

    # 3. The district is on the map with four speakers and playable audio.
    unit = public.get(f"/api/v1/map/units/{ds[0].id}").json()
    assert unit["unit"]["contributors"] == 4
    assert {r["id"] for r in unit["recordings"]} == {s["recording"] for s in speakers}
    audio = public.get(f"/api/v1/audio/{speakers[0]['recording']}")
    assert audio.status_code == 200 and b"".join(audio.streaming_content)[:4] == b"OggS"

    # 4. One speaker withdraws with their token.
    gone = speakers[0]
    r = post(public, "/api/v1/withdraw", {"token": gone["withdrawal_token"]})
    assert r.json() == {"deleted_recordings": 1}
    assert public.get(f"/api/v1/audio/{gone['recording']}").status_code == 404
    unit = public.get(f"/api/v1/map/units/{ds[0].id}").json()
    assert unit["unit"]["contributors"] == 3
    assert gone["recording"] not in json.dumps(unit)

    # 5. The next release excludes the withdrawn recording and counts it.
    res = build("v-e2e", tmp_path / "rel")
    with (tmp_path / "rel" / "nexse-v-e2e" / "manifest.tsv").open(encoding="utf-8") as f:
        ids = {row["recording_id"] for row in csv.DictReader(f, delimiter="\t")}
    assert ids == {s["recording"] for s in speakers[1:]}
    assert res.release.withdrawals_excluded == 1
