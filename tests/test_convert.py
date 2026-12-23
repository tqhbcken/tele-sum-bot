import subprocess

import imageio_ffmpeg

from sumbot.convert import needs_transcode, transcode_to_mp3


def test_m4a_needs_transcode():
    assert needs_transcode("audio/mp4", "meeting.m4a")
    assert needs_transcode("audio/x-m4a", None)
    assert needs_transcode(None, "voice.m4a")
    assert not needs_transcode("audio/ogg", "note.ogg")
    assert not needs_transcode("audio/mpeg", "talk.mp3")


def test_transcode_m4a_bytes_to_mp3():
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    import tempfile
    from pathlib import Path

    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp) / "tone.m4a"
        process = subprocess.run(
            [
                ffmpeg,
                "-y",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=440:duration=0.4",
                "-c:a",
                "aac",
                str(source),
            ],
            capture_output=True,
            check=False,
        )
        assert process.returncode == 0, process.stderr.decode("utf-8", errors="replace")
        mp3 = transcode_to_mp3(source.read_bytes(), "tone.m4a")
    assert mp3[:3] == b"ID3" or mp3[0] == 0xFF
    assert len(mp3) > 100
