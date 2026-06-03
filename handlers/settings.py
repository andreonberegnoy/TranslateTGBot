from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database.db import get_user, register_user, update_user
from config import (
    SUPPORTED_LANGUAGES, FORMALITY_OPTIONS,
    VAD_PAUSE_OPTIONS, QUIZ_COUNT_OPTIONS, WORD_HOUR_OPTIONS,
)


def _settings_keyboard(user: dict) -> InlineKeyboardMarkup:
    lang_label = SUPPORTED_LANGUAGES.get(user["target_lang"], user["target_lang"])
    form_label = FORMALITY_OPTIONS.get(user["formality"], user["formality"])
    vad_label = VAD_PAUSE_OPTIONS.get(user["vad_pause_ms"], f"{user['vad_pause_ms']} мс")

    return InlineKeyboardMarkup([
        [InlineKeyboardButton(f"🌍 Язык: {lang_label}", callback_data="settings:lang")],
        [InlineKeyboardButton(f"🎚 Формальность: {form_label}", callback_data="settings:formality")],
        [InlineKeyboardButton(f"🕘 Слово дня: {user['word_hour']:02d}:00 UTC", callback_data="settings:word_hour")],
        [InlineKeyboardButton(f"⏸ Пауза тишины: {vad_label}", callback_data="settings:vad")],
        [InlineKeyboardButton(f"📝 Слов в квизе: {user['quiz_count']}", callback_data="settings:quiz")],
    ])


def _settings_text(user: dict) -> str:
    return "⚙️ *Настройки*\n\nНажми на пункт чтобы изменить:"


async def cmd_settings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await get_user(user_id)
    if not user:
        await register_user(user_id)
        user = await get_user(user_id)

    await update.message.reply_text(
        _settings_text(user),
        reply_markup=_settings_keyboard(user),
        parse_mode="Markdown",
    )


async def settings_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    user = await get_user(user_id)
    if not user:
        await register_user(user_id)
        user = await get_user(user_id)

    if data == "settings:lang":
        buttons = [
            [InlineKeyboardButton(f"{'✓ ' if user['target_lang'] == k else ''}{v}", callback_data=f"set:lang:{k}")]
            for k, v in SUPPORTED_LANGUAGES.items()
        ]
        buttons.append([InlineKeyboardButton("« Назад", callback_data="settings:back")])
        await query.edit_message_text("🌍 Выбери язык перевода:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "settings:formality":
        buttons = [
            [InlineKeyboardButton(f"{'✓ ' if user['formality'] == k else ''}{v}", callback_data=f"set:formality:{k}")]
            for k, v in FORMALITY_OPTIONS.items()
        ]
        buttons.append([InlineKeyboardButton("« Назад", callback_data="settings:back")])
        await query.edit_message_text("🎚 Формальность перевода:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "settings:word_hour":
        buttons = []
        row = []
        for h in WORD_HOUR_OPTIONS:
            mark = "✓ " if user["word_hour"] == h else ""
            row.append(InlineKeyboardButton(f"{mark}{h:02d}:00", callback_data=f"set:word_hour:{h}"))
            if len(row) == 4:
                buttons.append(row)
                row = []
        if row:
            buttons.append(row)
        buttons.append([InlineKeyboardButton("« Назад", callback_data="settings:back")])
        await query.edit_message_text(
            "🕘 Время отправки слова дня (UTC):",
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    elif data == "settings:vad":
        buttons = [
            [InlineKeyboardButton(f"{'✓ ' if user['vad_pause_ms'] == ms else ''}{label}", callback_data=f"set:vad:{ms}")]
            for ms, label in VAD_PAUSE_OPTIONS.items()
        ]
        buttons.append([InlineKeyboardButton("« Назад", callback_data="settings:back")])
        await query.edit_message_text(
            "⏸ Пауза тишины до автостопа в Mini App:",
            reply_markup=InlineKeyboardMarkup(buttons),
        )

    elif data == "settings:quiz":
        buttons = [
            [InlineKeyboardButton(f"{'✓ ' if user['quiz_count'] == n else ''}{n} слов", callback_data=f"set:quiz:{n}")]
            for n in QUIZ_COUNT_OPTIONS
        ]
        buttons.append([InlineKeyboardButton("« Назад", callback_data="settings:back")])
        await query.edit_message_text("📝 Сколько слов в квизе:", reply_markup=InlineKeyboardMarkup(buttons))

    elif data == "settings:back":
        user = await get_user(user_id)
        await query.edit_message_text(
            _settings_text(user),
            reply_markup=_settings_keyboard(user),
            parse_mode="Markdown",
        )

    elif data.startswith("set:"):
        parts = data.split(":", 2)
        _, field, value = parts

        if field == "lang":
            await update_user(user_id, target_lang=value)
        elif field == "formality":
            await update_user(user_id, formality=value)
        elif field == "word_hour":
            await update_user(user_id, word_hour=int(value))
        elif field == "vad":
            await update_user(user_id, vad_pause_ms=int(value))
        elif field == "quiz":
            await update_user(user_id, quiz_count=int(value))

        user = await get_user(user_id)
        await query.edit_message_text(
            _settings_text(user),
            reply_markup=_settings_keyboard(user),
            parse_mode="Markdown",
        )
