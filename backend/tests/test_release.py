import csv
import json

import pytest
from django.core.management import call_command

from nexse.contributions.models import WithdrawalTombstone
from nexse.contributions.services import delete_contributor
from nexse.releases.builder import ReleaseError, build
from nexse.releases.models import Release
from tests.factories import contributor, recording

FLAC = b"fLaC-fake-audio"


def rows(path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter="\t"))


@pytest.fixture
def population(place, prompt_set):
    prov, ds = place
    p = prompt_set[1]
    # d0: 3 dataset-consenting speakers -> district level
    d0 = [contributor(prov, ds[0], consent_training=(i == 0), pseudonym="SECRET") for i in range(3)]
    for c in d0:
        recording(c, p, status="approved", form="DEMO_A", audio=FLAC)
    # d1: one speaker -> generalised to province (province has 4 released)
    lone = contributor(prov, ds[1], private_locality_note="SECRET_VILLAGE")
    recording(lone, p, status="approved", form="DEMO_B", audio=FLAC)
    # excluded: no dataset consent, pending, spoken consent, hidden form
    recording(contributor(prov, ds[0], consent_dataset=False), p, status="approved", audio=FLAC)
    recording(d0[1], p, status="pending", audio=FLAC)
    recording(
        contributor(prov, ds[0], assisted=True), None, status="approved", kind="spoken_consent", audio=FLAC
    )
    flagged = recording(d0[2], p, status="approved", form="SECRET_FORM", audio=FLAC)
    flagged.local_written_form_flagged = True
    flagged.save()
    return prov, ds, d0, lone


def test_release_contents(tmp_path, population):
    prov, ds, d0, lone = population
    res = build("vtest", tmp_path)
    root = res.path
    m = rows(root / "manifest.tsv")
    assert len(m) == 5
    assert {r["location_level"] for r in m} == {"district", "province"}
    gen = [r for r in m if r["location_level"] == "province"]
    assert len(gen) == 1 and gen[0]["district_id"] == "" and gen[0]["province_id"] == prov.id
    assert len({r["client_id"] for r in m}) == 4
    body = (root / "manifest.tsv").read_text()
    for secret in ("SECRET", str(d0[0].id), "spoken_consent"):
        assert secret not in body
    assert all((root / r["path"]).read_bytes() == FLAC for r in m)
    training = rows(root / "training_manifest.tsv")
    assert len(training) == 1
    cv = rows(root / "cv_validated.tsv")
    assert list(cv[0].keys())[:3] == ["client_id", "path", "sentence"]
    atlas = rows(root / "word_atlas.tsv")
    assert sum(int(a["recordings"]) for a in atlas) == 5
    meta = json.loads((root / "metadata.json").read_text())
    assert meta["counts"]["recordings"] == 5 and meta["license"] == "CC-BY-SA-4.0"
    assert "Datasheet" in (root / "DATASHEET.md").read_text()
    sums = (root / "CHECKSUMS.sha256").read_text()
    assert "manifest.tsv" in sums and "audio/" in sums
    assert Release.objects.get(version="vtest").counts["recordings"] == 5
    with pytest.raises(ReleaseError):
        build("vtest", tmp_path)


def test_client_ids_not_linkable_across_releases(tmp_path, population):
    a = {r["client_id"] for r in rows(build("v1", tmp_path).path / "manifest.tsv")}
    b = {r["client_id"] for r in rows(build("v2", tmp_path).path / "manifest.tsv")}
    assert a.isdisjoint(b)


def test_withdrawal_excluded_and_k_recomputed(tmp_path, population):
    prov, ds, d0, lone = population
    build("v1", tmp_path, include_audio=False)
    delete_contributor(d0[0])
    res = build("v2", tmp_path, archive=True)
    assert res.path.name == "nexse-v2.tar.gz"
    m = rows(tmp_path / "nexse-v2" / "manifest.tsv")
    # d0 now has 2 released speakers < k: generalised; province has 3 -> still released
    assert {r["location_level"] for r in m} == {"province"}
    assert res.release.withdrawals_excluded == WithdrawalTombstone.objects.count() >= 1


def test_below_k_everywhere_is_withheld(tmp_path, place, prompt_set):
    prov, ds = place
    recording(contributor(prov, ds[0]), prompt_set[1], status="approved", audio=FLAC)
    res = build("v1", tmp_path, dry_run=True)
    assert res.counts["recordings"] == 0 and res.counts["withheld_below_k"] == 1
    assert res.release is None


def test_command(tmp_path, population, capsys):
    call_command("build_release", "vcmd", "--out", str(tmp_path), "--no-audio")
    assert "Release vcmd" in capsys.readouterr().out


def test_public_release_list(client, db):
    import datetime

    from nexse.releases.models import Release

    Release.objects.create(
        version="v2027.01",
        released_on=datetime.date(2027, 1, 1),
        license="CC-BY-SA-4.0",
        counts={"recordings": 5},
    )
    data = client.get("/api/v1/releases").json()["releases"]
    assert data[0]["version"] == "v2027.01" and data[0]["counts"] == {"recordings": 5}
