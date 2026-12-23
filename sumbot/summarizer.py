from __future__ import annotations

import tempfile
from pathlib import Path

from google import genai
from google.genai import types

from .config import Settings

SYSTEM_INSTRUCTION = (
    "Bạn tóm tắt hội thoại bằng tiếng Việt, ngắn và trung thực. "
    "Chỉ dùng thông tin có trong nội dung được đưa. "
    "Không bịa tên người, số liệu, quyết định hay việc cần làm. "
    "Nếu một mục không có dữ kiện, ghi đúng cụm Không có."
)

TEXT_PROMPT = """Tóm tắt đoạn hội thoại dưới đây.

Định dạng bắt buộc:
Chủ đề: một câu
Diễn biến:
- các ý chính theo đúng thứ tự thời gian
Việc cần làm:
- việc, người phụ trách và hạn nếu được nói tới
Điểm chưa rõ:
- chỉ những chỗ hội thoại còn mơ hồ

Hội thoại:
{transcript}"""

AUDIO_PROMPT = """Nghe đoạn ghi âm này và tóm tắt hội thoại bằng tiếng Việt.

Định dạng bắt buộc:
Chủ đề: một câu
Diễn biến:
- các ý chính theo thứ tự, ghi tên người nói nếu phân biệt được giọng
Việc cần làm:
- việc, người phụ trách và hạn nếu được nói tới
Điểm chưa rõ:
- chỗ nghe không rõ hoặc còn mơ hồ

Không chép nguyên văn cả đoạn. Nếu không có lời nói, nói rõ là bản ghi không có thoại."""

INLINE_LIMIT = 15 * 1024 * 1024


class Summarizer:
    def __init__(self, settings: Settings) -> None:
        self._model = settings.gemini_model
        self._client = genai.Client(api_key=settings.gemini_api_key)

    def summarize_text(self, transcript: str) -> str:
        return self._generate(TEXT_PROMPT.format(transcript=transcript))

    def summarize_audio(self, data: bytes, mime_type: str, note: str | None = None) -> str:
        prompt = AUDIO_PROMPT
        if note:
            prompt = f"{AUDIO_PROMPT}\n\nGhi chú kèm theo file:\n{note.strip()}"
        if len(data) > INLINE_LIMIT:
            return self._generate_uploaded_audio(data, mime_type, prompt)
        part = types.Part.from_bytes(data=data, mime_type=mime_type)
        return self._generate([prompt, part])

    def _generate_uploaded_audio(self, data: bytes, mime_type: str, prompt: str) -> str:
        suffix = _suffix_for_mime(mime_type)
        path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as handle:
                handle.write(data)
                path = Path(handle.name)
            uploaded = self._client.files.upload(file=str(path))
            return self._generate([prompt, uploaded])
        finally:
            if path is not None:
                path.unlink(missing_ok=True)

    def _generate(self, contents) -> str:
        response = self._client.models.generate_content(
            model=self._model,
            contents=contents,
            config=types.GenerateContentConfig(system_instruction=SYSTEM_INSTRUCTION),
        )
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            raise RuntimeError("Gemini không trả về nội dung tóm tắt.")
        return text


def _suffix_for_mime(mime_type: str) -> str:
    return {
        "audio/mp3": ".mp3",
        "audio/wav": ".wav",
        "audio/ogg": ".ogg",
        "audio/aac": ".aac",
        "audio/flac": ".flac",
        "audio/aiff": ".aiff",
    }.get(mime_type, ".audio")
