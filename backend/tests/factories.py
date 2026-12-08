"""Small helpers to create contributors and recordings directly in the DB."""

from __future__ import annotations

import itertools

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.files.base import ContentFile

from nexse.contributions.models import Contributor, Recording
from nexse.contributions.services import audio_storage
from nexse.core.models import ConsentVersion, Variety
from nexse.lib import tokens

_n = itertools.count()


def contributor(prov, district=None, **kw) -> Contributor:
    data = dict(
        variety=Variety.objects.get(code="kmr"),
        country_id=prov.country_id,
        province=prov,
        district=district,
        consent_version=ConsentVersion.objects.get(is_current=True),
        consent_language="en",
        consent_publish_map=True,
        consent_dataset=True,
        consent_training=False,
        withdrawal_token_hash=tokens.hash_token(tokens.new_token()),
    )
    data.update(kw)
    return Contributor.objects.create(**data)


def recording(contrib: Contributor, prompt=None, status="pending", form="", audio: bytes | None = None, **kw):
    i = next(_n)
    rec = Recording.objects.create(
        contributor=contrib,
        kind=kw.pop("kind", Recording.Kind.PROMPT),
        prompt=prompt,
        status=status,
        local_written_form=form,
        local_written_script="latn" if form else "",
        **kw,
    )
    storage = audio_storage()
    rec.stream_key = storage.save(f"stream/{rec.id}.ogg", ContentFile(audio or b"OggS-fake-%d" % i))
    if audio is not None:
        rec.dataset_key = storage.save(f"dataset/{rec.id}.flac", ContentFile(audio))
    rec.duration_ms = 1500
    rec.save()
    return rec


def user(name: str, *roles: str):
    u = get_user_model().objects.create_user(name, password="x" * 16)
    for r in roles:
        u.groups.add(Group.objects.get(name=r))
    return u
