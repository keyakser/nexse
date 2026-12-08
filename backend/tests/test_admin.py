import datetime
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from nexse.contributions.models import Contributor, Recording, WithdrawalTombstone
from nexse.core.models import AuditLog, ConsentVersion
from nexse.prompts.models import PromptSet
from tests.factories import contributor, recording

REPO = Path(__file__).resolve().parents[2]


@pytest.fixture
def admin_client(client, db):
    u = get_user_model().objects.create_superuser("root", password="x" * 16)
    client.force_login(u)
    return client


def test_consent_text_immutable_once_used(place):
    prov, ds = place
    cv = ConsentVersion.objects.get(is_current=True)
    cv.texts = {**cv.texts, "en": "changed"}
    cv.save()  # unused: allowed
    contributor(prov, ds[0])
    cv.texts = {**cv.texts, "en": "changed again"}
    with pytest.raises(ValidationError):
        cv.save()
    new = ConsentVersion.objects.create(version="1", effective_from=datetime.date.today(), texts={"en": "x"})
    new.make_current()
    assert ConsentVersion.objects.get(is_current=True) == new


def test_admin_pages_load(admin_client, place, prompt_set):
    prov, ds = place
    recording(contributor(prov, ds[0]), prompt_set[1])
    for url in [
        "/admin/",
        "/admin/translations/",
        "/admin/contributions/contributor/",
        "/admin/contributions/recording/",
        "/admin/contributions/suggestion/",
        "/admin/core/consentversion/",
        "/admin/core/auditlog/",
        "/admin/prompts/promptset/",
        "/admin/prompts/promptset/import/",
        "/admin/validation/flag/",
        "/admin/validation/variantgroup/",
    ]:
        assert admin_client.get(url).status_code == 200, url


def test_contributor_admin_hides_personal_fields(admin_client, place):
    prov, ds = place
    c = contributor(
        prov, ds[0], pseudonym="SECRET_NICK", private_locality_note="SECRET_VILLAGE", gender="SECRET_G"
    )
    body = admin_client.get(f"/admin/contributions/contributor/{c.pk}/change/").content.decode()
    for s in ("SECRET_NICK", "SECRET_VILLAGE", "SECRET_G"):
        assert s not in body


def test_erasure_action(admin_client, place, prompt_set):
    prov, ds = place
    c = contributor(prov, ds[0])
    r = recording(c, prompt_set[1], status="approved")
    admin_client.post(
        "/admin/contributions/contributor/", {"action": "erase", "_selected_action": [str(c.pk)]}
    )
    assert not Contributor.objects.filter(pk=c.pk).exists()
    assert WithdrawalTombstone.objects.filter(recording_id=r.id).exists()
    assert AuditLog.objects.get(action="erasure_request").actor.username == "root"


def test_hide_action_audited(admin_client, place, prompt_set):
    prov, ds = place
    r = recording(contributor(prov, ds[0]), prompt_set[1], status="approved")
    admin_client.post("/admin/contributions/recording/", {"action": "hide", "_selected_action": [str(r.pk)]})
    r.refresh_from_db()
    assert r.status == Recording.Status.HIDDEN
    assert AuditLog.objects.filter(action="recording.hide", object_id=str(r.pk)).exists()


def test_prompt_import_via_admin(admin_client, db):
    data = (REPO / "prompts" / "sets" / "kmr" / "0-placeholder.yaml").read_bytes()
    resp = admin_client.post(
        "/admin/prompts/promptset/import/",
        {"file": SimpleUploadedFile("0-placeholder.yaml", data), "activate": "on"},
    )
    assert resp.status_code == 302
    pset = PromptSet.objects.get(version="0-placeholder")
    assert pset.status == "active" and pset.prompts.count() == 4
    assert AuditLog.objects.filter(action="prompts.import").exists()
    bad = admin_client.post("/admin/prompts/promptset/import/", {"file": SimpleUploadedFile("x.txt", b"hi")})
    assert "Use a .yaml" in bad.content.decode()


def test_consent_admin_make_current_and_audit(admin_client, db):
    new = ConsentVersion.objects.create(version="9", effective_from=datetime.date.today(), texts={"en": "x"})
    admin_client.post("/admin/core/consentversion/", {"action": "make_current", "_selected_action": [new.pk]})
    new.refresh_from_db()
    assert new.is_current
    assert AuditLog.objects.filter(action="consent.make_current").exists()


def test_admin_dashboard(admin_client, place, prompt_set):
    from nexse.members.models import Member

    prov, ds = place
    recording(contributor(prov, ds[0]), prompt_set[1])
    r = admin_client.get("/admin/")
    assert r.status_code == 200
    body = r.content.decode()
    assert "Work queues" in body and "Recordings awaiting review" in body
    assert "Activity, last 30 days" in body and 'class="nx-bar"' in body
    assert "nexse/admin.css" in body
    assert " style=" not in body.split('id="content"')[1]  # CSP: no inline styles in our markup

    u = get_user_model().objects.create_user("m1", password="y" * 16)
    m = Member.objects.create(user=u, display_name="Dilan", show_on_leaderboard=True)
    r = admin_client.post(
        "/admin/members/member/", {"action": "suspend", "_selected_action": [m.pk]}, follow=True
    )
    assert r.status_code == 200
    u.refresh_from_db()
    assert not u.is_active
    assert AuditLog.objects.filter(action="member.suspend", object_id=str(m.pk)).exists()
    r = admin_client.get(f"/admin/members/member/{m.pk}/change/")
    assert r.status_code == 200 and "m1" not in r.content.decode().split('id="content"')[1]
