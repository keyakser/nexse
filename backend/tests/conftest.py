import datetime
import shutil
import subprocess

import pytest
from django.contrib.gis.geos import MultiPolygon, Point, Polygon
from django.core.cache import cache

from config.celery import app as celery_app

HAS_FFMPEG = shutil.which("ffmpeg") is not None
needs_ffmpeg = pytest.mark.skipif(not HAS_FFMPEG, reason="ffmpeg not installed")


@pytest.fixture(autouse=True)
def _isolated(settings, tmp_path):
    settings.STORAGES = {
        **settings.STORAGES,
        "audio": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
            "OPTIONS": {"location": str(tmp_path / "audio")},
        },
    }
    settings.UPLOAD_TMP_DIR = tmp_path / "uploads"
    settings.MEDIA_ROOT = tmp_path / "media"
    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = True
    cache.clear()
    yield
    cache.clear()


def tone(path, seconds=1.5, freq=440, fmt="webm"):
    """Synthetic test audio (a sine tone), never a real voice."""
    codec = {"webm": ["-c:a", "libopus"], "wav": [], "ogg": ["-c:a", "libopus"]}[fmt]
    subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency={freq}:duration={seconds}",
            "-metadata",
            "title=SECRET-TITLE",
            *codec,
            str(path),
        ],
        check=True,
    )
    return path.read_bytes()


@pytest.fixture
def place(db):
    """A small gazetteer: one province with three districts."""
    from nexse.gazetteer.models import District, GazetteerVersion, Province

    v = GazetteerVersion.objects.create(version="test")

    def sq(x):
        return MultiPolygon(Polygon(((x, 0), (x + 1, 0), (x + 1, 1), (x, 1), (x, 0))), srid=4326)

    prov = Province.objects.create(
        id="tr.p",
        country_id="TR",
        official_name="P",
        official_name_latin="P",
        geom=sq(0),
        geom_web=sq(0),
        centroid=Point(0.5, 0.5, srid=4326),
        introduced_in=v,
    )
    districts = [
        District.objects.create(
            id=f"tr.p.d{i}",
            country_id="TR",
            province=prov,
            official_name_latin=f"D{i}",
            geom=sq(0),
            geom_web=sq(0),
            centroid=Point(0.5, 0.5, srid=4326),
            introduced_in=v,
        )
        for i in range(3)
    ]
    return prov, districts


@pytest.fixture
def prompt_set(db):
    from nexse.core.models import Variety
    from nexse.prompts.models import Concept, Prompt, PromptSet

    ps = PromptSet.objects.create(variety=Variety.objects.get(code="kmr"), version="t", status="active")
    concept = Concept.objects.create(code="PLACEHOLDER_CONCEPT_01")
    read = Prompt.objects.create(
        prompt_set=ps, code="PLACEHOLDER_PROMPT_01", type="read", text="PLACEHOLDER_PROMPT_01"
    )
    elicit = Prompt.objects.create(
        prompt_set=ps,
        code="PLACEHOLDER_PROMPT_02",
        type="elicit",
        concept=concept,
        meaning_texts={"en": "[PLACEHOLDER]"},
    )
    return ps, read, elicit


def contributor_payload(prov, district=None, **kw):
    data = {
        "variety": "kmr",
        "country": "TR",
        "province": prov.id,
        "district": getattr(district, "id", district or ""),
        "consent_version": "0-draft",
        "consent_language": "en",
        "consent_map": True,
        "consent_dataset": True,
        "consent_training": False,
    }
    data.update(kw)
    return data


@pytest.fixture
def today():
    return datetime.date.today()
