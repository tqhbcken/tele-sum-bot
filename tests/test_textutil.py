from datetime import datetime, timezone
from types import SimpleNamespace

from sumbot.textutil import format_turn, normalize_audio_mime, split_text


def test_split_text_keeps_short_message():
    assert split_text("xin chào") == ["xin chào"]


def test_split_text_breaks_on_newline():
    line = "abcdefghijklmnopqrst"
    body = line + "\n" + ("x" * 40)
    assert split_text(body, limit=30) == [line, "x" * 30, "x" * 10]


def test_format_forwarded_user():
    message = SimpleNamespace(
        text="mai họp lúc 9h",
        caption=None,
        date=datetime(2026, 12, 1, 3, 0, tzinfo=timezone.utc),
        forward_origin=SimpleNamespace(type="user", sender_user=SimpleNamespace(full_name="Lan")),
        from_user=SimpleNamespace(full_name="Bạn", username="ban"),
    )
    rendered = format_turn(message)
    assert rendered is not None
    assert "[Lan · chuyển tiếp | 10:00 01/12]" in rendered
    assert "mai họp lúc 9h" in rendered


def test_normalize_voice_mime():
    assert normalize_audio_mime("audio/ogg", None) == "audio/ogg"
    assert normalize_audio_mime("audio/mpeg", "talk.mp3") == "audio/mp3"
    assert normalize_audio_mime("audio/aac", "clip.aac") == "audio/aac"
