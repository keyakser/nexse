import pytest

from nexse.lib import audiocheck


@pytest.mark.parametrize(
    ("head", "kind"),
    [
        (b"\x1a\x45\xdf\xa3" + b"\0" * 8, "webm"),
        (b"OggS" + b"\0" * 8, "ogg"),
        (b"\0\0\0\x20ftypM4A ", "mp4"),
        (b"RIFF\0\0\0\0WAVE", "wav"),
        (b"RIFF\0\0\0\0AVI ", None),
        (b"ID3\x03\0\0\0\0\0\0\0\0", None),
        (b"%PDF", None),
        (b"", None),
    ],
)
def test_sniff(head, kind):
    assert audiocheck.sniff(head) == kind


def test_every_kind_has_extension():
    assert set(audiocheck.EXTENSIONS) == {"webm", "ogg", "mp4", "wav"}
