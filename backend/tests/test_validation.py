import pytest
from django.urls import reverse

from nexse.contributions.models import Recording
from nexse.core.models import AuditLog
from nexse.gazetteer.models import District
from nexse.validation import services as svc
from nexse.validation.models import Flag, Transcript, VariantGroup
from tests.factories import contributor, recording, user


@pytest.fixture
def people(db):
    return user("v1", "validator"), user("v2", "validator"), user("v3", "validator")


def test_two_approvals_approve_and_update_disclosure(
    place, prompt_set, people, django_capture_on_commit_callbacks
):
    prov, ds = place
    recs = [recording(contributor(prov, ds[0]), prompt_set[1]) for _ in range(3)]
    v1, v2, _ = people
    with django_capture_on_commit_callbacks(execute=True):
        for r in recs:
            assert svc.review(r, v1, "approve") == "pending"
            assert svc.review(r, v2, "approve") == "approved"
    assert District.objects.get(id=ds[0].id).is_public
    assert Recording.objects.filter(status="approved").count() == 3


def test_mixed_reviews_need_a_third(place, prompt_set, people):
    prov, ds = place
    r = recording(contributor(prov, ds[0]), prompt_set[1])
    v1, v2, v3 = people
    svc.review(r, v1, "approve")
    assert svc.review(r, v2, "reject", ["audio_quality"]) == "pending"
    assert svc.review(r, v3, "reject", ["prompt_mismatch"]) == "rejected"


def test_review_rules(place, prompt_set, people):
    prov, ds = place
    r = recording(contributor(prov, ds[0]), prompt_set[1])
    v1, *_ = people
    with pytest.raises(svc.ReviewError, match="reason"):
        svc.review(r, v1, "reject", ["made-up"])
    with pytest.raises(svc.ReviewError, match="decision"):
        svc.review(r, v1, "maybe")
    svc.review(r, v1, "approve")
    with pytest.raises(svc.ReviewError, match="already"):
        svc.review(r, v1, "approve")
    assert r not in svc.queue_for(v1)


def test_queue_excludes_spoken_consent_and_unprocessed(place, prompt_set, people):
    prov, ds = place
    c = contributor(prov, ds[0], assisted=True)
    recording(c, None, kind=Recording.Kind.SPOKEN_CONSENT)
    unprocessed = recording(c, prompt_set[1])
    Recording.objects.filter(pk=unprocessed.pk).update(stream_key="")
    ok = recording(c, prompt_set[1])
    assert list(svc.queue_for(people[0])) == [ok]


def test_transcripts_are_versioned(place, prompt_set, people):
    prov, ds = place
    r = recording(contributor(prov, ds[0]), prompt_set[1])
    svc.add_transcript(r, people[0], "transcript", "", "DEMO_A")
    t2 = svc.add_transcript(r, people[1], "transcript", "", "DEMO_B")
    assert t2.version == 2 and t2.language == "kmr"
    assert [t.text for t in svc.current_transcripts(r)] == ["DEMO_B"]
    assert Transcript.objects.filter(recording=r).count() == 2
    with pytest.raises(svc.ReviewError):
        svc.add_transcript(r, people[0], "poem", "", "x")
    with pytest.raises(svc.ReviewError):
        svc.add_transcript(r, people[0], "gloss", "en", "  ")


def test_tags_are_append_only(place, prompt_set, people):
    prov, ds = place
    r = recording(contributor(prov, ds[0]), prompt_set[1])
    tag = svc.add_tag(r, people[0], "lexical", "note")
    svc.retract_tag(tag, people[1])
    assert svc.active_tags(r).count() == 0
    assert r.variation_tags.count() == 2
    with pytest.raises(svc.ReviewError):
        svc.add_tag(r, people[0], "vibes")


def test_flags_hide_and_audit(place, prompt_set, people, django_capture_on_commit_callbacks):
    prov, ds = place
    mod = user("m", "moderator")
    r = recording(contributor(prov, ds[0]), prompt_set[1], status="approved", form="DEMO_FORM")
    f1 = svc.raise_flag(r, people[0], "written_form_personal")
    svc.resolve_flag(f1, mod, "hide_written_form")
    r.refresh_from_db()
    assert r.local_written_form_flagged and r.status == "approved"
    f2 = svc.raise_flag(r, people[0], "personal_data")
    with django_capture_on_commit_callbacks(execute=True):
        svc.resolve_flag(f2, mod, "hide_recording")
    r.refresh_from_db()
    assert r.status == "hidden"
    assert Flag.objects.filter(status="open").count() == 0
    log = AuditLog.objects.filter(action__startswith="flag.")
    assert log.count() == 2
    assert all("DEMO_FORM" not in str(e.details) for e in log)
    with pytest.raises(svc.ReviewError):
        svc.raise_flag(r, people[0], "dislike")


def test_variant_buckets_and_assignment(place, prompt_set, people):
    prov, ds = place
    p = prompt_set[1]
    a = recording(contributor(prov, ds[0]), p, status="approved", form="Demo_Form")
    b = recording(contributor(prov, ds[1]), p, status="approved", form="demo_form")
    c = recording(contributor(prov, ds[2]), p, status="approved", form="OTHER")
    recording(contributor(prov, ds[2]), p, status="pending", form="demo_form")
    buckets = svc.forms_for_prompt(p.id)
    assert [len(b["recordings"]) for b in buckets] == [2, 1]
    assert set(buckets[0]["forms"]) == {"Demo_Form", "demo_form"}
    g = svc.create_group(p.id, "DEMO_GROUP", "demo_form", people[0])
    assert svc.assign_group([str(a.id), str(b.id)], g, people[0]) == 2
    assert set(g.recordings.all()) == {a, b}
    svc.assign_group([str(a.id)], None, people[0])
    a.refresh_from_db()
    assert a.variant_group is None and c.variant_group is None
    with pytest.raises(svc.ReviewError):
        svc.create_group(p.id, " ", "", people[0])
    assert VariantGroup.objects.count() == 1


def test_pages_require_roles(client, place, prompt_set, people):
    prov, ds = place
    r = recording(contributor(prov, ds[0]), prompt_set[1])
    assert client.get("/validate/").status_code == 302  # login
    nobody = user("nobody")
    client.force_login(nobody)
    assert client.get("/validate/").status_code == 403
    client.force_login(people[0])
    assert client.get("/validate/").status_code == 200
    assert client.get("/validate/flags/").status_code == 403
    assert client.get("/validate/variants/").status_code == 403
    page = client.get(reverse("validation:review"))
    assert page.status_code == 200 and str(r.id) in page.content.decode()
    audio = client.get(reverse("validation:audio", args=[r.id]))
    assert audio.status_code == 200 and audio["Cache-Control"] == "private, no-store"


def test_review_form_flow(client, place, prompt_set, people):
    prov, ds = place
    r = recording(contributor(prov, ds[0]), prompt_set[1])
    client.force_login(people[0])
    resp = client.post(
        "/validate/review/",
        {
            "recording": r.id,
            "decision": "approve",
            "transcript": "DEMO_T",
            "tags": ["lexical"],
            "flag": "other",
        },
    )
    assert resp.status_code == 302
    assert r.reviews.count() == 1 and r.transcripts.count() == 1 and r.flags.count() == 1
    resp = client.post("/validate/review/", {"recording": r.id, "decision": "reject"}, follow=True)
    assert "already" in resp.content.decode() or "reason" in resp.content.decode()


def test_linguist_and_moderator_pages(client, place, prompt_set):
    prov, ds = place
    p = prompt_set[1]
    r = recording(contributor(prov, ds[0]), p, status="approved", form="DEMO")
    ling = user("l", "linguist")
    client.force_login(ling)
    assert client.get("/validate/variants/").status_code == 200
    assert "DEMO" in client.get(f"/validate/variants/{p.id}/").content.decode()
    client.post(
        f"/validate/variants/{p.id}/", {"recordings": [r.id], "new_label": "DEMO_G", "new_form": "DEMO"}
    )
    r.refresh_from_db()
    assert r.variant_group.label == "DEMO_G"
    client.post(
        f"/validate/recordings/{r.id}/",
        {"action": "transcript", "kind": "gloss", "language": "en", "text": "x"},
    )
    client.post(f"/validate/recordings/{r.id}/", {"action": "flag", "reason": "other"})
    assert r.transcripts.count() == 1
    mod = user("m", "moderator")
    client.force_login(mod)
    flag = r.flags.get()
    assert client.get("/validate/flags/").status_code == 200
    client.post(f"/validate/flags/{flag.pk}/resolve", {"action": "dismiss"})
    flag.refresh_from_db()
    assert flag.status == "resolved"


def test_spoken_consent_only_for_moderators(client, place, people):
    prov, ds = place
    r = recording(contributor(prov, ds[0], assisted=True), None, kind=Recording.Kind.SPOKEN_CONSENT)
    client.force_login(people[0])
    assert client.get(reverse("validation:audio", args=[r.id])).status_code == 403
    assert client.get(reverse("validation:recording", args=[r.id])).status_code == 403
