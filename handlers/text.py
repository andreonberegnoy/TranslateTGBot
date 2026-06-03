from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database.db import get_user, register_user, save_phrase
from services.translator import translate
from handlers.save_cache import store, get, remove


async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    text = update.message.text.strip()

    if not text:
        return

    user = await get_user(user_id)
    if not user:
        await register_user(user_id)
        user = await get_user(user_id)

    processing = await update.message.reply_text("◌ Перевожу...")

    try:
        translated, detected = translate(text, user["target_lang"], user["formality"])
    except Exception as e:
        await processing.edit_text(f"Ошибка перевода: {e}")
        return

    detected_upper = detected.upper() if detected else "?"
    target = user["target_lang"]

    # Если написано на целевом языке — переводим на русский
    detected_base = detected_upper.split("-")[0]
    target_base = target.split("-")[0]
    if detected_base == target_base:
        try:
            translated, _ = translate(text, "RU", user["formality"])
        except Exception as e:
            await processing.edit_text(f"Ошибка перевода: {e}")
            return
        target = "RU"

    store(processing.message_id, text, translated, detected_upper)

    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("⭐ Сохранить", callback_data=f"save|{processing.message_id}"),
            InlineKeyboardButton("🔄 Формальность", callback_data="toggle_formality"),
        ]
    ])

    await processing.edit_text(translated, reply_markup=keyboard)



async def handle_save_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    parts = query.data.split("|")
    if len(parts) < 2:
        return

    message_id = int(parts[1])
    user_id = query.from_user.id

    data = get(message_id)
    if not data:
        await query.answer("Уже сохранено или истекло", show_alert=False)
        return

    await save_phrase(user_id, data["original"], data["translation"], data["source_lang"])
    remove(message_id)
    await query.answer("✅ Сохранено в словарик", show_alert=False)


async def handle_toggle_formality(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id

    from database.db import get_user, update_user
    from config import FORMALITY_OPTIONS

    user = await get_user(user_id)
    options = list(FORMALITY_OPTIONS.keys())
    current = user["formality"]
    next_idx = (options.index(current) + 1) % len(options)
    next_formality = options[next_idx]
    next_label = FORMALITY_OPTIONS[next_formality]

    await update_user(user_id, formality=next_formality)
    await query.answer(f"Формальность: {next_label}", show_alert=False)
