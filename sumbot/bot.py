from __future__ import annotations

import asyncio
import io
import logging
from dataclasses import dataclass, field

from telegram import Message, Update
from telegram.constants import ChatAction, ChatType
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

from .config import Settings
from .convert import TranscodeError, needs_transcode, transcode_to_mp3
from .summarizer import Summarizer
from .textutil import format_turn, normalize_audio_mime, split_text

logger = logging.getLogger(__name__)

HELP_TEXT = (
    "Gửi hội thoại theo một trong hai cách:\n"
    "1. Dán chữ hoặc chuyển tiếp nhiều tin. Bot gom vài giây rồi tóm tắt. "
    "Gõ /sum nếu muốn tóm tắt ngay, /clear để bỏ phần đang gom.\n"
    "2. Gửi voice hoặc file ghi âm (m4a, ogg, mp3, wav, aac, flac). "
    "File m4a được chuyển sang mp3 rồi mới tóm tắt.\n\n"
    "Bot dùng trong chat riêng với bạn."
)


@dataclass
class PendingBatch:
    lines: list[str] = field(default_factory=list)
    status_message_id: int | None = None
    task: asyncio.Task | None = None
    lock: asyncio.Lock = field(default_factory=asyncio.Lock)


class AudioDocument(filters.MessageFilter):
    def filter(self, message: Message) -> bool:
        document = message.document
        if document is None:
            return False
        mime = document.mime_type or ""
        name = (document.file_name or "").lower()
        return mime.startswith("audio/") or name.endswith(".m4a") or needs_transcode(mime, document.file_name)


audio_document = AudioDocument()


def build_application(settings: Settings) -> Application:
    summarizer = Summarizer(settings)
    application = (
        Application.builder()
        .token(settings.telegram_token)
        .concurrent_updates(True)
        .build()
    )
    application.bot_data["settings"] = settings
    application.bot_data["summarizer"] = summarizer
    application.bot_data["batches"] = {}

    application.add_handler(CommandHandler("start", start))
    application.add_handler(CommandHandler("help", start))
    application.add_handler(CommandHandler("sum", sum_now))
    application.add_handler(CommandHandler("clear", clear_batch))
    application.add_handler(MessageHandler(filters.ChatType.PRIVATE & filters.TEXT & ~filters.COMMAND, on_text))
    application.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE & (filters.VOICE | filters.AUDIO | audio_document),
            on_audio,
        )
    )
    application.add_handler(MessageHandler(~filters.ChatType.PRIVATE, not_private))
    return application


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(HELP_TEXT)


async def not_private(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None or message.chat.type == ChatType.PRIVATE:
        return
    if message.text and message.text.startswith("/"):
        await message.reply_text("Mở chat riêng với bot rồi gửi đoạn hội thoại hoặc file ghi âm vào đó.")


async def on_text(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None:
        return
    line = format_turn(message)
    if not line:
        return
    batch = _batch_for(context, message.chat_id)
    async with batch.lock:
        batch.lines.append(line)
        count = len(batch.lines)
        status = await _upsert_status(
            message,
            batch,
            f"Đã nhận {count} tin. Bot sẽ tóm tắt sau vài giây.\n/sum để tóm tắt ngay, /clear để hủy.",
        )
        batch.status_message_id = status
        _reschedule(context, message.chat_id, batch)


async def sum_now(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None:
        return
    if message.chat.type != ChatType.PRIVATE:
        await message.reply_text("Hãy gõ /sum trong chat riêng với bot.")
        return
    batch = _batch_for(context, message.chat_id)
    async with batch.lock:
        if batch.task and not batch.task.done():
            batch.task.cancel()
        if not batch.lines:
            await message.reply_text("Chưa có tin nào để tóm tắt. Hãy dán hoặc chuyển tiếp hội thoại trước.")
            return
    await _flush(context, message.chat_id)


async def clear_batch(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None:
        return
    batch = _batch_for(context, message.chat_id)
    async with batch.lock:
        if batch.task and not batch.task.done():
            batch.task.cancel()
        batch.lines.clear()
        batch.task = None
        status_id = batch.status_message_id
        batch.status_message_id = None
    if status_id:
        await context.bot.edit_message_text(
            chat_id=message.chat_id,
            message_id=status_id,
            text="Đã hủy phần hội thoại đang gom.",
        )
    else:
        await message.reply_text("Không có hội thoại nào đang chờ.")


async def on_audio(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    message = update.message
    if message is None:
        return
    settings: Settings = context.application.bot_data["settings"]
    attachment = message.voice or message.audio or message.document
    if attachment is None:
        return
    size = getattr(attachment, "file_size", None) or 0
    if size > settings.max_audio_bytes:
        await message.reply_text("File lớn hơn 20 MB. Telegram không cho bot tải file này. Hãy gửi bản ngắn hơn.")
        return

    file_name = getattr(attachment, "file_name", None)
    source_mime = getattr(attachment, "mime_type", None)
    status = await message.reply_text("Đang nhận bản ghi...")
    await context.bot.send_chat_action(chat_id=message.chat_id, action=ChatAction.TYPING)
    try:
        payload = await _download(context, attachment.file_id)
        if needs_transcode(source_mime, file_name):
            await status.edit_text("Đang chuyển file m4a sang mp3...")
            payload = await asyncio.to_thread(transcode_to_mp3, payload, file_name)
            mime = "audio/mp3"
        else:
            mime = normalize_audio_mime(source_mime, file_name)
        await status.edit_text("Đang nghe bản ghi và tóm tắt...")
        note = (message.caption or "").strip() or None
        summary = await asyncio.to_thread(
            context.application.bot_data["summarizer"].summarize_audio,
            payload,
            mime,
            note,
        )
    except TranscodeError:
        logger.exception("Audio transcode failed")
        await status.edit_text("Không chuyển được file m4a sang mp3. Hãy gửi lại file hoặc thử bản mp3/wav.")
        return
    except Exception:
        logger.exception("Audio summary failed")
        await status.edit_text("Không tóm tắt được bản ghi. Kiểm tra GEMINI_API_KEY, model, hoặc gửi lại file.")
        return
    await _send_summary(message.chat_id, context, summary, edit_message_id=status.message_id)


def _batch_for(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> PendingBatch:
    batches: dict[int, PendingBatch] = context.application.bot_data["batches"]
    batch = batches.get(chat_id)
    if batch is None:
        batch = PendingBatch()
        batches[chat_id] = batch
    return batch


def _reschedule(context: ContextTypes.DEFAULT_TYPE, chat_id: int, batch: PendingBatch) -> None:
    if batch.task and not batch.task.done():
        batch.task.cancel()
    batch.task = asyncio.create_task(_debounced_flush(context, chat_id))


async def _debounced_flush(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    settings: Settings = context.application.bot_data["settings"]
    try:
        await asyncio.sleep(settings.debounce_seconds)
    except asyncio.CancelledError:
        return
    await _flush(context, chat_id)


async def _flush(context: ContextTypes.DEFAULT_TYPE, chat_id: int) -> None:
    batch = _batch_for(context, chat_id)
    async with batch.lock:
        if not batch.lines:
            return
        transcript = "\n\n".join(batch.lines)
        count = len(batch.lines)
        status_id = batch.status_message_id
        batch.lines.clear()
        batch.status_message_id = None
        batch.task = None

    if status_id:
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=status_id,
            text=f"Đang tóm tắt {count} tin...",
        )
    await context.bot.send_chat_action(chat_id=chat_id, action=ChatAction.TYPING)
    try:
        summary = await asyncio.to_thread(
            context.application.bot_data["summarizer"].summarize_text,
            transcript,
        )
    except Exception:
        logger.exception("Text summary failed")
        notice = "Không tóm tắt được. Kiểm tra GEMINI_API_KEY và GEMINI_MODEL trong file .env, rồi gửi lại."
        if status_id:
            await context.bot.edit_message_text(chat_id=chat_id, message_id=status_id, text=notice)
        else:
            await context.bot.send_message(chat_id=chat_id, text=notice)
        return
    await _send_summary(chat_id, context, summary, edit_message_id=status_id)


async def _upsert_status(message: Message, batch: PendingBatch, text: str) -> int:
    status_message_id = batch.status_message_id
    if status_message_id:
        await message.get_bot().edit_message_text(
            chat_id=message.chat_id,
            message_id=status_message_id,
            text=text,
        )
        return status_message_id
    sent = await message.reply_text(text)
    return sent.message_id


async def _download(context: ContextTypes.DEFAULT_TYPE, file_id: str) -> bytes:
    telegram_file = await context.bot.get_file(file_id)
    buffer = io.BytesIO()
    await telegram_file.download_to_memory(buffer)
    return buffer.getvalue()


async def _send_summary(
    chat_id: int,
    context: ContextTypes.DEFAULT_TYPE,
    summary: str,
    edit_message_id: int | None,
) -> None:
    parts = split_text(summary)
    if not parts:
        parts = ["Bản tóm tắt trống."]
    first, *rest = parts
    if edit_message_id:
        await context.bot.edit_message_text(chat_id=chat_id, message_id=edit_message_id, text=first)
    else:
        await context.bot.send_message(chat_id=chat_id, text=first)
    for part in rest:
        await context.bot.send_message(chat_id=chat_id, text=part)
