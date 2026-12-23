from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg

CONTAINER_MIMES = {
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "video/mp4",
    "application/mp4",
}
CONTAINER_SUFFIXES = {".m4a", ".mp4"}


class TranscodeError(RuntimeError):
    """File audio could not be converted to a format Gemini accepts."""


def needs_transcode(mime_type: str | None, file_name: str | None = None) -> bool:
    suffix = _suffix(file_name)
    if suffix in CONTAINER_SUFFIXES:
        return True
    if mime_type:
        base = mime_type.lower().split(";")[0].strip()
        if base in CONTAINER_MIMES:
            return True
    return False


def transcode_to_mp3(data: bytes, file_name: str | None = None) -> bytes:
    suffix = _suffix(file_name) or ".m4a"
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / f"input{suffix}"
        target = Path(tmp) / "output.mp3"
        source.write_bytes(data)
        process = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i",
                str(source),
                "-vn",
                "-ac",
                "1",
                "-ar",
                "16000",
                "-codec:a",
                "libmp3lame",
                "-b:a",
                "64k",
                str(target),
            ],
            capture_output=True,
            check=False,
        )
        if process.returncode != 0 or not target.exists() or target.stat().st_size == 0:
            detail = process.stderr.decode("utf-8", errors="replace").strip().splitlines()
            tail = detail[-1] if detail else "ffmpeg không tạo được file mp3"
            raise TranscodeError(tail)
        return target.read_bytes()


def _suffix(file_name: str | None) -> str:
    if not file_name or "." not in file_name:
        return ""
    return "." + file_name.rsplit(".", 1)[-1].lower()
