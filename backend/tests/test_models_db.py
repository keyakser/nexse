"""Database-level privacy and consistency constraints (needs PostGIS)."""

import datetime

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.db import IntegrityError, transaction
from django.test import Client

from nexse.contributions.models import Contributor, Recording
from nexse.core.models import ConsentVersion, Variety
from nexse.gazetteer.models import Country, GazetteerVersion, Province
from nexse.lib import tokens

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup():
    v = GazetteerVersion.objects.create(version="t")
    sq = MultiPolygon(Polygon(((0, 0), (1, 0), (1, 1), (0, 1), (0, 0))), srid=4326)
    prov = Province.objects.create(
        id="tr.x",
        country_id="TR",
        official_name_latin="X",
        geom=sq,
        geom_web=sq,
        centroid=Point(0.5, 0.5, srid=4326),
        introduced_in=v,
    )
    consent = ConsentVersion.objects.create(version="test", effective_from=datetime.date(2026, 1, 1))
    return prov, consent


def make_contributor(prov, consent, **kw):
    data = dict(
        variety=Variety.objects.get(code="kmr"),
        country=Country.objects.get(code="TR"),
        province=prov,
        consent_version=consent,
        consent_language="en",
        consent_publish_map=True,
        withdrawal_token_hash=tokens.hash_token(tokens.new_token()),
    )
    data.update(kw)
    return Contributor.objects.create(**data)


def test_map_consent_is_required(setup):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_contributor(*setup, consent_publish_map=False)


def test_prompt_recording_needs_prompt(setup):
    c = make_contributor(*setup)
    with pytest.raises(IntegrityError), transaction.atomic():
        Recording.objects.create(contributor=c, kind=Recording.Kind.PROMPT)
    Recording.objects.create(contributor=c, kind=Recording.Kind.FREE_SPEECH)


def test_local_written_form_is_only_nfc_normalised(setup):
    c = make_contributor(*setup)
    r = Recording.objects.create(
        contributor=c, kind=Recording.Kind.FREE_SPEECH, local_written_form="EZ dîtim ك"
    )
    r.refresh_from_db()
    # i + combining circumflex is composed to î; case, spelling and the
    # Arabic kaf are left exactly as typed.
    assert r.local_written_form == "EZ dîtim ك"


def test_withdrawal_cascade_deletes_recordings(setup):
    c = make_contributor(*setup)
    Recording.objects.create(contributor=c, kind=Recording.Kind.FREE_SPEECH)
    c.delete()
    assert not Recording.objects.exists()


def test_public_config_has_no_secrets():
    r = Client().get("/api/v1/config")
    body = r.json()
    assert body["dataset_license"] == "CC-BY-SA-4.0"
    assert "secret" not in r.content.decode().lower()
    assert r["Content-Security-Policy"].startswith("default-src 'self'")
    assert "geolocation=()" in r["Permissions-Policy"]
