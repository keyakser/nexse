import json

import pytest

from nexse.contributions import disclosure
from nexse.validation.models import Transcript, VariantGroup
from tests.factories import contributor, recording, user


@pytest.fixture
def world(place, prompt_set):
    """d0: 3 contributors (public). d1: 1 contributor (province aggregate)."""
    prov, ds = place
    p = prompt_set[1]
    g = VariantGroup.objects.create(prompt=p, label="DEMO_GROUP_A", representative_form="DEMO_A")
    recs = [
        recording(
            contributor(prov, ds[0], pseudonym="SECRET_NAME"),
            p,
            status="approved",
            form="DEMO_A",
            variant_group=g,
        )
        for _ in range(3)
    ]
    lone = recording(
        contributor(prov, ds[1], private_locality_note="SECRET_VILLAGE"), p, status="approved", form="DEMO_B"
    )
    recording(contributor(prov, ds[2]), p, status="pending", form="PENDING_FORM")
    hidden = recording(contributor(prov, ds[0]), p, status="hidden", form="HIDDEN_FORM")
    disclosure.recompute()
    return prov, ds, p, recs, lone, hidden


def test_counts_never_below_k(client, world):
    prov, ds, *_ = world
    data = client.get("/api/v1/map/provinces").json()
    props = {f["id"]: f["properties"] for f in data["features"]}
    assert props["tr.p"]["public"] and props["tr.p"]["contributors"] == 4
    dist = client.get(f"/api/v1/map/provinces/{prov.id}/districts").json()
    dprops = {f["id"]: f["properties"] for f in dist["features"]}
    assert dprops[ds[0].id]["contributors"] == 3
    assert dprops[ds[1].id] == dprops[ds[1].id] | {"public": False, "contributors": 0}


def test_unit_responses_respect_disclosure(client, world):
    prov, ds, p, recs, lone, hidden = world
    d0 = client.get(f"/api/v1/map/units/{ds[0].id}").json()
    assert {r["id"] for r in d0["recordings"]} == {str(r.id) for r in recs}
    assert d0["recordings"][0]["variant_group"]["label"] == "DEMO_GROUP_A"
    assert client.get(f"/api/v1/map/units/{ds[1].id}").status_code == 404
    agg = client.get(f"/api/v1/map/units/{prov.id}").json()
    assert [r["id"] for r in agg["recordings"]] == [str(lone.id)]
    assert agg["recordings"][0]["level"] == "province"
    body = json.dumps([d0, agg])
    for secret in ("SECRET_NAME", "SECRET_VILLAGE", "PENDING_FORM", "HIDDEN_FORM"):
        assert secret not in body


def test_flagged_written_form_hidden(client, world):
    _, ds, _, recs, *_ = world
    recs[0].local_written_form = "FLAGGED"
    recs[0].local_written_form_flagged = True
    recs[0].save()
    body = client.get(f"/api/v1/map/units/{ds[0].id}").content.decode()
    assert "FLAGGED" not in body


def test_audio_only_for_public(client, world):
    prov, ds, p, recs, lone, hidden = world
    assert client.get(f"/api/v1/audio/{recs[0].id}").status_code == 200
    assert client.get(f"/api/v1/audio/{lone.id}").status_code == 200  # province level
    assert client.get(f"/api/v1/audio/{hidden.id}").status_code == 404


def test_audio_hidden_when_below_k_everywhere(client, place, prompt_set):
    prov, ds = place
    r = recording(contributor(prov, ds[0]), prompt_set[1], status="approved")
    disclosure.recompute()
    assert client.get(f"/api/v1/audio/{r.id}").status_code == 404
    assert client.get(f"/api/v1/map/units/{prov.id}").status_code == 404


def test_wordmap_spellings_search(client, world):
    prov, ds, p, recs, lone, _ = world
    Transcript.objects.create(
        recording=lone, kind="transcript", language="kmr", text="Ḑemo transcript", author=user("v")
    )
    wm = client.get(f"/api/v1/map/wordmap?prompt={p.id}").json()
    units = {u["unit"]: u for u in wm["units"]}
    assert units[ds[0].id]["dominant"] == wm["groups"][0]["id"]
    assert units[prov.id]["dominant"] is None
    sp = client.get(f"/api/v1/map/spellings?prompt={p.id}").json()
    assert [(f["form"], f["recordings"]) for f in sp["forms"]] == [("DEMO_A", 3), ("DEMO_B", 1)]
    s = client.get("/api/v1/map/search?q=demo transcript").json()
    assert s["forms"] and s["forms"][0]["form"] == "DEMO_B"
    ds[0].refresh_search_text()
    ds[0].save()
    s = client.get("/api/v1/map/search?q=d0").json()
    assert s["places"][0]["id"] == ds[0].id
    assert client.get("/api/v1/map/search?q=x").json() == {"places": [], "prompts": [], "forms": []}
    assert client.get("/api/v1/map/random").json()["unit"] in {ds[0].id, prov.id}
    prompts = client.get("/api/v1/map/prompts?variety=kmr").json()["prompts"]
    assert {pp["code"]: pp["recordings"] for pp in prompts}["PLACEHOLDER_PROMPT_01"] == 4


def test_filters(client, world):
    _, ds, p, recs, *_ = world
    from nexse.validation import services as svc

    svc.add_tag(recs[0], user("v"), "lexical")
    data = client.get(f"/api/v1/map/units/{ds[0].id}?tag=lexical").json()
    assert [r["id"] for r in data["recordings"]] == [str(recs[0].id)]
    assert client.get(f"/api/v1/map/units/{ds[0].id}?prompt=abc").json()["recordings"] == []
    assert client.get(f"/api/v1/map/units/{ds[0].id}?variety=zza").json()["recordings"] == []


def test_kri_and_stats(client, world, settings):
    settings.NEXSE = settings.NEXSE | {"KRI_PROVINCES": ["tr.p"], "AGGREGATE_COUNTERS_ENABLED": True}
    assert len(client.get("/api/v1/map/kri").json()["features"]) == 1
    st = client.get("/api/v1/map/stats").json()
    assert st["k"] == 3 and st["recordings"] == 4


def test_highlight_uses_public_places_only(client, world):
    prov, ds, p, recs, lone, hidden = world
    data = client.get("/api/v1/map/highlight").json()
    assert data["prompt"]["id"] == p.id
    units = {r["unit"]: r for r in data["recordings"]}
    assert set(units) == {ds[0].id, prov.id}  # d1 is folded into its province
    assert units[prov.id]["place"] == ""
    body = json.dumps(data)
    for secret in ("SECRET_NAME", "SECRET_VILLAGE", "PENDING_FORM", "HIDDEN_FORM", str(hidden.id)):
        assert secret not in body


def test_highlight_empty(client, db):
    assert client.get("/api/v1/map/highlight").json() == {"prompt": None, "recordings": []}
