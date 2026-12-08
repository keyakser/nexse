import json

import pytest
from django.test import Client

from nexse.contributions.models import Contributor, Recording
from nexse.members.models import Member
from nexse.validation.models import Review
from tests.conftest import contributor_payload
from tests.factories import contributor, recording

pytestmark = pytest.mark.django_db
PW = "a-long-test-passphrase"


def post(c, url, data=None):
    return c.post(url, json.dumps(data or {}), content_type="application/json")


def signup(c, username, display=None, board=True):
    r = post(
        c,
        "/api/v1/auth/signup",
        {
            "username": username,
            "password": PW,
            "display_name": display or username,
            "show_on_leaderboard": board,
            "accept_rules": True,
        },
    )
    assert r.status_code == 200, r.content
    return r.json()


def test_signup_login_logout_and_validation():
    c = Client()
    me = signup(c, "alice", "Alîce")
    assert me["authenticated"] and me["display_name"] == "Alîce"
    assert post(c, "/api/v1/auth/logout").json() == {"authenticated": False}
    assert c.get("/api/v1/auth/me").json() == {"authenticated": False}
    assert post(c, "/api/v1/auth/login", {"username": "alice", "password": "nope"}).status_code == 400
    assert post(c, "/api/v1/auth/login", {"username": "alice", "password": PW}).json()["authenticated"]
    bad = [
        {"username": "a", "password": PW, "accept_rules": True},
        {"username": "bob", "password": "short", "accept_rules": True},
        {"username": "bob", "password": PW},
        {"username": "ALICE", "password": PW, "accept_rules": True},
        {"username": "bob", "password": PW, "accept_rules": True, "display_name": "me@example.com"},
    ]
    for data in bad:
        assert post(Client(), "/api/v1/auth/signup", data).status_code == 400, data
    assert not hasattr(Member.objects.get().user, "email") or Member.objects.get().user.email == ""


def test_profile_update_and_password():
    c = Client()
    signup(c, "alice", board=False)
    me = post(c, "/api/v1/auth/me", {"display_name": "Ali", "show_on_leaderboard": True}).json()
    assert me["display_name"] == "Ali" and me["show_on_leaderboard"]
    assert post(c, "/api/v1/auth/password", {"old": "x", "new": PW + "2"}).status_code == 400
    assert post(c, "/api/v1/auth/password", {"old": PW, "new": PW + "2"}).status_code == 200
    assert c.get("/api/v1/auth/me").json()["authenticated"]


def test_member_recording_link_and_no_self_review(place, prompt_set):
    prov, ds = place
    c = Client()
    signup(c, "alice")
    r = post(c, "/api/v1/contributions", contributor_payload(prov, ds[0]))
    assert r.status_code == 200
    own = recording(Contributor.objects.get(), prompt_set[1])
    other = recording(contributor(prov, ds[0]), prompt_set[1])
    nxt = c.get("/api/v1/review/next").json()
    assert nxt["recording"]["id"] == str(other.id) and nxt["remaining"] == 1
    assert "pseudonym" not in json.dumps(nxt)
    assert post(c, f"/api/v1/review/{own.id}", {"decision": "approve"}).status_code == 403
    assert c.get(f"/api/v1/review/{other.id}/audio").status_code == 200
    assert Client().get(f"/api/v1/review/{other.id}/audio").status_code == 404


def test_two_member_votes_approve(place, prompt_set, django_capture_on_commit_callbacks):
    prov, ds = place
    rec = recording(contributor(prov, ds[0]), prompt_set[1])
    for name in ("aa1", "aa2"):
        c = Client()
        signup(c, name)
        with django_capture_on_commit_callbacks(execute=True):
            r = post(c, f"/api/v1/review/{rec.id}", {"decision": "approve"})
        assert r.status_code == 200
    rec.refresh_from_db()
    assert rec.status == Recording.Status.APPROVED
    c = Client()
    signup(c, "aa3")
    assert c.get("/api/v1/review/next").json()["recording"] is None
    assert (
        post(c, f"/api/v1/review/{rec.id}", {"decision": "reject", "reasons": ["audio_quality"]}).status_code
        == 400
    )


def test_review_requires_login_and_daily_cap(place, prompt_set, settings):
    prov, ds = place
    assert Client().get("/api/v1/review/next").status_code == 401
    settings.NEXSE = settings.NEXSE | {"MEMBER_DAILY_VOTES": 1}
    recs = [recording(contributor(prov, ds[0]), prompt_set[1]) for _ in range(2)]
    c = Client()
    signup(c, "alice")
    assert post(c, f"/api/v1/review/{recs[0].id}", {"decision": "approve"}).status_code == 200
    assert post(c, f"/api/v1/review/{recs[1].id}", {"decision": "approve"}).status_code == 429


def test_leaderboard_opt_in_only(place, prompt_set):
    prov, ds = place
    shown, hidden = Client(), Client()
    signup(shown, "shown", "Shown")
    signup(hidden, "hidden", "Hidden", board=False)
    for c in (shown, hidden):
        post(c, "/api/v1/contributions", contributor_payload(prov, ds[0]))
    for m in Member.objects.all():
        cont = Contributor.objects.get(member=m)
        for _ in range(2 if m.display_name == "Shown" else 3):
            recording(cont, prompt_set[1], status="approved", approved_at="2026-12-01T00:00:00Z")
    rows = Client().get("/api/v1/community/leaderboard?metric=recordings&period=all").json()["rows"]
    assert rows == [{"rank": 1, "display_name": "Shown", "count": 2}]
    body = json.dumps(rows)
    assert "shown" not in body.replace("Shown", "")  # login name never exposed
    post(
        shown,
        f"/api/v1/review/{recording(contributor(prov, ds[1]), prompt_set[1]).id}",
        {"decision": "approve"},
    )
    rev = shown.get("/api/v1/community/leaderboard?metric=reviews&period=week").json()
    assert rev["rows"][0]["count"] == 1 and rev["you"]["display_name"] == "Shown"
    assert Client().get("/api/v1/community/leaderboard?metric=x").status_code == 400


def test_delete_account_keeps_reviews_and_optionally_recordings(place, prompt_set):
    prov, ds = place
    c = Client()
    signup(c, "alice")
    post(c, "/api/v1/contributions", contributor_payload(prov, ds[0]))
    recording(Contributor.objects.get(member__isnull=False), prompt_set[1])
    other = recording(contributor(prov, ds[1]), prompt_set[1])
    post(c, f"/api/v1/review/{other.id}", {"decision": "approve"})
    assert post(c, "/api/v1/auth/delete", {"password": "wrong"}).status_code == 400
    r = post(c, "/api/v1/auth/delete", {"password": PW, "delete_recordings": True})
    assert r.json() == {"deleted_recordings": 1}
    assert Member.objects.count() == 0
    review = Review.objects.get()
    assert review.reviewer.username.startswith("deleted-") and not review.reviewer.is_active
    assert post(Client(), "/api/v1/auth/login", {"username": "alice", "password": PW}).status_code == 400


def test_totals_threshold(place, prompt_set, settings):
    prov, ds = place
    for _ in range(3):
        recording(contributor(prov, ds[0]), prompt_set[1], status="approved")
    assert Client().get("/api/v1/community/totals").json() == {"available": False}
    settings.NEXSE = settings.NEXSE | {"AGGREGATE_MIN_CONTRIBUTORS": 3, "AGGREGATE_COUNTERS_ENABLED": True}
    t = Client().get("/api/v1/community/totals").json()
    assert t["available"] and t["speakers"] == 3
