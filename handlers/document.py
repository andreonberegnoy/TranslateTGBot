import io
from telegram import Update
from telegram.ext import ContextTypes
from database.db import get_user, register_user
from services.extractor import extract_pdf, extract_image
from services.translator import translate_chunks

SUPPORTED_IMAGE_MIME = {"image/jpeg", "image/png", "image/webp", "image/bmp", "image/tiff"}


async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    msg = update.message

    doc = msg.document
    photo = msg.photo

    user = await get_user(user_id)
    if not user:
        await register_user(user_id)
        user = await get_user(user_id)

    processing = await msg.reply_text("◌ Обрабатываю файл...")

    if photo:
        file_obj = await context.bot.get_file(photo[-1].file_id)
        buf = io.BytesIO()
        await file_obj.download_to_memory(buf)
        try:
            text = extract_image(buf.getvalue())
        except Exception as e:
            await processing.edit_text(f"Ошибка OCR: {e}")
            return
    elif doc:
        mime = doc.mime_type or ""
        file_obj = await context.bot.get_file(doc.file_id)
        buf = io.BytesIO()
        await file_obj.download_to_memory(buf)
        raw = buf.getvalue()

        if mime == "application/pdf":
            try:
                text = extract_pdf(raw)
            except Exception as e:
                await processing.edit_text(f"Ошибка чтения PDF: {e}")
                return
        elif mime in SUPPORTED_IMAGE_MIME:
            try:
                text = extract_image(raw)
            except Exception as e:
                await processing.edit_text(f"Ошибка OCR: {e}")
                return
        else:
            await processing.edit_text("Формат не поддерживается. Поддерживаются: PDF, JPEG, PNG, WEBP.")
            return
    else:
        return

    if not text:
        await processing.edit_text("Текст не найден в файле.")
        return

    await processing.edit_text("◌ Перевожу...")

    try:
        translated, detected = translate_chunks(text, user["target_lang"], user["formality"])
    except Exception as e:
        await processing.edit_text(f"Ошибка перевода: {e}")
        return

    detected_upper = detected.upper() if detected else "?"
    header = f"[{detected_upper} → {user['target_lang']}]"

    if len(translated) > 4000:
        chunks = [translated[i:i+4000] for i in range(0, len(translated), 4000)]
        await processing.edit_text(f"{header}\n\n{chunks[0]}")
        for chunk in chunks[1:]:
            await msg.reply_text(chunk)
    else:
        await processing.edit_text(f"{header}\n\n{translated}")
