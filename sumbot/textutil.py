from __future__ import annotations

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from telegram import Message

VN_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
TELEGRAM_TEXT_LIMIT = 4000

MIME_BY_SUFFIX = {
    ".mp3": "audio/mp3",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".oga": "audio/ogg",
    ".opus": "audio/ogg",
    ".aac": "audio/aac",
    ".flac": "audio/flac",
    ".aiff": "audio/aiff",
    ".aif": "audio/aiff",
    ".m4a": "audio/aac",
    ".mp4": "audio/aac",
}

MIME_ALIASES = {
    "audio/mpeg": "audio/mp3",
    "audio/mp3": "audio/mp3",
    "audio/x-wav": "audio/wav",
    "audio/wav": "audio/wav",
    "audio/wave": "audio/wav",
    "audio/ogg": "audio/ogg",
    "audio/opus": "audio/ogg",
    "audio/vorbis": "audio/ogg",
    "audio/aac": "audio/aac",
    "audio/x-aac": "audio/aac",
    "audio/flac": "audio/flac",
    "audio/x-flac": "audio/flac",
    "audio/aiff": "audio/aiff",
    "audio/x-aiff": "audio/aiff",
    "audio/mp4": "audio/aac",
    "audio/m4a": "audio/aac",
    "audio/x-m4a": "audio/aac",
}


def split_text(text: str, limit: int = TELEGRAM_TEXT_LIMIT) -> list[str]:
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= limit:
        return [cleaned]
    parts: list[str] = []
    rest = cleaned
    while rest:
        if len(rest) <= limit:
            parts.append(rest)
            break
        cut = rest.rfind("\n", 0, limit)
        if cut < limit // 2:
            cut = limit
        parts.append(rest[:cut].rstrip())
        rest = rest[cut:].lstrip("\n")
    return [part for part in parts if part]


def speaker_label(message: Message) -> str:
    origin = message.forward_origin
    if origin is not None:
        kind = getattr(origin, "type", "")
        if kind == "user" and getattr(origin, "sender_user", None):
            return origin.sender_user.full_name
        if kind == "hidden_user":
            return getattr(origin, "sender_user_name", None) or "Ẩn danh"
        if kind == "chat" and getattr(origin, "sender_chat", None):
            title = origin.sender_chat.title or "Nhóm"
            author = getattr(origin, "author_signature", None)
            return f"{title} ({author})" if author else title
        if kind == "channel" and getattr(origin, "chat", None):
            return origin.chat.title or "Kênh"
        return "Người gửi"
    user = message.from_user
    if user:
        return user.full_name or user.username or "Bạn"
    return "Bạn"


def format_when(moment: datetime | None) -> str:
    if moment is None:
        return ""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(VN_TZ).strftime("%H:%M %d/%m")


def format_turn(message: Message) -> str | None:
    body = (message.text or message.caption or "").strip()
    if not body:
        return None
    when = format_when(message.date)
    forwarded = " · chuyển tiếp" if message.forward_origin else ""
    header = f"[{speaker_label(message)}{forwarded} | {when}]" if when else f"[{speaker_label(message)}{forwarded}]"
    return f"{header}\n{body}"


def normalize_audio_mime(mime_type: str | None, file_name: str | None = None) -> str:
    if mime_type:
        mapped = MIME_ALIASES.get(mime_type.lower().split(";")[0].strip())
        if mapped:
            return mapped
    if file_name and "." in file_name:
        suffix = "." + file_name.rsplit(".", 1)[-1].lower()
        if suffix in MIME_BY_SUFFIX:
            return MIME_BY_SUFFIX[suffix]
    return "audio/ogg"
