"""Audio pipeline (ffmpeg), run by the Celery worker.

For every uploaded recording:

* the original is re-muxed without any container metadata and kept privately;
* a loudness-normalised Opus file (48 kHz mono) is made for streaming;
* a 16 kHz mono 16-bit FLAC is made for the dataset;
* duration, sample rate and a checksum are recorded.
"""

from __future__ import annotations

import hashlib
import json
import logging
import subprocess
import tempfile
from pathlib import Path

from celery import shared_task
from django.core.files.base import ContentFile
from django.core.files.storage import storages

from nexse.contributions.models import Recording

log = logging.getLogger(__name__)

FFMPEG = ["ffmpeg", "-hide_banner", "-loglevel", "error", "-nostdin", "-y"]
STREAM_EXT = "ogg"
DATASET_EXT = "flac"


class AudioError(RuntimeError):
    pass


def _run(args: list[str]) -> str:
    proc = subprocess.run(args, capture_output=True, text=True, timeout=300, check=False)  # noqa: S603
    if proc.returncode != 0:
        raise AudioError(proc.stderr.strip()[-500:])
    return proc.stdout


def probe(path: Path) -> tuple[int, int]:
    """(duration in ms, sample rate) of the first audio stream."""
    out = _run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "a:0",
            "-show_entries",
            "stream=sample_rate:format=duration",
            "-of",
            "json",
            str(path),
        ]
    )
    data = json.loads(out)
    streams = data.get("streams") or []
    if not streams:
        raise AudioError("no audio stream")
    duration = float(data.get("format", {}).get("duration") or 0)
    if duration <= 0:
        # Browser WebM files often lack a duration header: decode to measure.
        out = _run(FFMPEG + ["-progress", "pipe:1", "-i", str(path), "-f", "null", "-"])
        times = [ln.split("=", 1)[1] for ln in out.splitlines() if ln.startswith("out_time_us=")]
        duration = int(times[-1]) / 1_000_000 if times else 0.0
    return int(duration * 1000), int(streams[0].get("sample_rate") or 0)


def strip_metadata(src: Path, dst: Path) -> None:
    try:
        _run(
            FFMPEG
            + [
                "-i",
                str(src),
                "-map",
                "0:a:0",
                "-map_metadata",
                "-1",
                "-map_chapters",
                "-1",
                "-c",
                "copy",
                str(dst),
            ]
        )
    except AudioError:
        # Some containers cannot be stream-copied; re-encode losslessly-enough.
        _run(
            FFMPEG
            + [
                "-i",
                str(src),
                "-map",
                "0:a:0",
                "-map_metadata",
                "-1",
                "-c:a",
                "libopus",
                "-b:a",
                "96k",
                str(dst.with_suffix(".ogg")),
            ]
        )
        dst.with_suffix(".ogg").replace(dst)


def make_stream(src: Path, dst: Path) -> None:
    _run(
        FFMPEG
        + [
            "-i",
            str(src),
            "-map",
            "0:a:0",
            "-map_metadata",
            "-1",
            "-ac",
            "1",
            "-ar",
            "48000",
            "-af",
            "loudnorm=I=-18:TP=-2:LRA=11",
            "-c:a",
            "libopus",
            "-b:a",
            "48k",
            str(dst),
        ]
    )


def make_dataset(src: Path, dst: Path) -> None:
    _run(
        FFMPEG
        + [
            "-i",
            str(src),
            "-map",
            "0:a:0",
            "-map_metadata",
            "-1",
            "-ac",
            "1",
            "-ar",
            "16000",
            "-sample_fmt",
            "s16",
            "-c:a",
            "flac",
            str(dst),
        ]
    )


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def process_recording(self, recording_id: str) -> None:  # type: ignore[no-untyped-def]
    try:
        rec = Recording.objects.get(id=recording_id)
    except Recording.DoesNotExist:
        return  # withdrawn before processing
    storage = storages["audio"]
    incoming = rec.original_key
    if not incoming or not incoming.startswith("incoming/"):
        return  # already processed
    ext = Path(incoming).suffix
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        src, clean = t / f"in{ext}", t / f"clean{ext}"
        stream, dataset = t / f"s.{STREAM_EXT}", t / f"d.{DATASET_EXT}"
        with storage.open(incoming, "rb") as f:
            src.write_bytes(f.read())
        try:
            strip_metadata(src, clean)
            duration_ms, rate = probe(clean)
            make_stream(clean, stream)
            make_dataset(clean, dataset)
        except AudioError as e:
            log.warning("audio processing failed for a recording: %s", str(e)[:200])
            if self.request.retries >= self.max_retries:
                Recording.objects.filter(id=rec.id).update(status=Recording.Status.REJECTED)
                return
            raise self.retry(exc=e) from e
        data = clean.read_bytes()
        rec.original_key = storage.save(f"originals/{rec.id}{ext}", ContentFile(data))
        rec.stream_key = storage.save(f"stream/{rec.id}.{STREAM_EXT}", ContentFile(stream.read_bytes()))
        rec.dataset_key = storage.save(f"dataset/{rec.id}.{DATASET_EXT}", ContentFile(dataset.read_bytes()))
    rec.duration_ms, rec.sample_rate = duration_ms, rate
    rec.checksum_sha256 = hashlib.sha256(data).hexdigest()
    if not Recording.objects.filter(id=rec.id).exists():
        # Withdrawn while processing: remove what we just wrote.
        for key in (rec.original_key, rec.stream_key, rec.dataset_key):
            storage.delete(key)
    else:
        rec.save(
            update_fields=[
                "original_key",
                "stream_key",
                "dataset_key",
                "duration_ms",
                "sample_rate",
                "checksum_sha256",
            ]
        )
    storage.delete(incoming)
