"""Recognise accepted audio containers by their first bytes (not by name/MIME).

Accepted: WebM/Matroska (Chrome, Firefox), Ogg, MP4/M4A (Safari), WAV.
Anything else is rejected before it reaches ffmpeg.
"""

from __future__ import annotations

WEBM = "webm"
OGG = "ogg"
MP4 = "mp4"
WAV = "wav"

EXTENSIONS = {WEBM: "webm", OGG: "ogg", MP4: "m4a", WAV: "wav"}


def sniff(head: bytes) -> str | None:
    """Return the container type of a file from its first 12+ bytes."""
    if head.startswith(b"\x1a\x45\xdf\xa3"):
        return WEBM
    if head.startswith(b"OggS"):
        return OGG
    if len(head) >= 12 and head[4:8] == b"ftyp":
        return MP4
    if len(head) >= 12 and head.startswith(b"RIFF") and head[8:12] == b"WAVE":
        return WAV
    return None
