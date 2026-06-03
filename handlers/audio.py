import io
import logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database.db import get_user, register_user
from services.transcriber import transcribe
from services.translator import translate
from handlers.save_cache import store

logger = logging.getLogger(__name__)


async def handle_audio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    msg = update.message

    voice = msg.voice or msg.audio or msg.video_note
    if not voice:
        return

    user = await get_user(user_id)
    if not user:
        await register_user(user_id)
        user = await get_user(user_id)

    processing = await msg.reply_text("◌ Транскрибирую...")
    mime_type = getattr(voice, "mime_type", None) or "audio/ogg"

    try:
        file = await context.bot.get_file(voice.file_id)
        buf = io.BytesIO()
        await file.download_to_memory(buf)
        audio_bytes = buf.getvalue()
        logger.info(f"Downloaded audio: {len(audio_bytes)} bytes, mime={mime_type}, file_path={file.file_path}")
    except Exception as e:
        await processing.edit_text(f"Не удалось скачать файл: {e}")
        return

    if not audio_bytes:
        await processing.edit_text("Аудиофайл пустой.")
        return

    try:
        transcript = await transcribe(audio_bytes, language=None, mime_type=mime_type)
    except Exception as e:
        logger.error(f"Transcription error: {e}")
        await processing.edit_text(f"Ошибка транскрипции: {e}")
        return

    if not transcript:
        await processing.edit_text("Не удалось распознать речь в аудио.")
        return

    # Сообщение 1 — транскрипция
    await processing.edit_text(transcript)

    processing2 = await msg.reply_text("◌ Перевожу...")

    try:
        translated, detected = translate(transcript, user["target_lang"], user["formality"])
    except Exception as e:
        await processing2.edit_text(f"Ошибка перевода: {e}")
        return

    detected_upper = detected.upper() if detected else "?"
    target = user["target_lang"]

    if detected_upper.split("-")[0] == target.split("-")[0]:
        try:
            translated, _ = translate(transcript, "RU", user["formality"])
        except Exception as e:
            await processing2.edit_text(f"Ошибка перевода: {e}")
            return
        target = "RU"

    store(processing2.message_id, transcript, translated, detected_upper)

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("⭐ Сохранить фразу", callback_data=f"save|{processing2.message_id}")]
    ])

    # Сообщение 2 — перевод + кнопка
    await processing2.edit_text(translated, reply_markup=keyboard)
