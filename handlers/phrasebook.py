import io
from datetime import datetime
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database.db import (
    get_user, register_user, get_phrasebook, count_phrasebook,
    delete_phrase, get_random_phrases, export_phrasebook,
)
from config import QUIZ_COUNT_DEFAULT

PAGE_SIZE = 5
_quiz_sessions: dict[int, dict] = {}


async def cmd_phrasebook(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    await _show_phrasebook(update.message.reply_text, user_id, offset=0)


async def _show_phrasebook(reply_fn, user_id: int, offset: int):
    total = await count_phrasebook(user_id)
    if total == 0:
        await reply_fn("Словарик пуст. Сохраняй фразы кнопкой ⭐ под переводом.")
        return

    phrases = await get_phrasebook(user_id, offset=offset, limit=PAGE_SIZE)
    lines = []
    buttons = []

    for p in phrases:
        date = p["saved_at"][:10] if p["saved_at"] else ""
        lines.append(f"🔹 *{p['original']}*\n    → {p['translation']}  _{date}_")
        buttons.append([InlineKeyboardButton(f"🗑 Удалить: {p['original'][:30]}", callback_data=f"pb:del:{p['id']}")])

    nav = []
    if offset > 0:
        nav.append(InlineKeyboardButton("◀ Назад", callback_data=f"pb:page:{offset - PAGE_SIZE}"))
    if offset + PAGE_SIZE < total:
        nav.append(InlineKeyboardButton("▶ Далее", callback_data=f"pb:page:{offset + PAGE_SIZE}"))
    if nav:
        buttons.append(nav)

    text = f"📚 Словарик ({offset + 1}–{min(offset + PAGE_SIZE, total)} из {total}):\n\n" + "\n\n".join(lines)
    await reply_fn(text, reply_markup=InlineKeyboardMarkup(buttons), parse_mode="Markdown")


async def phrasebook_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    user_id = query.from_user.id
    data = query.data

    if data.startswith("pb:del:"):
        phrase_id = int(data.split(":")[2])
        await delete_phrase(phrase_id, user_id)
        total = await count_phrasebook(user_id)
        if total == 0:
            await query.edit_message_text("Словарик пуст.")
            return
        await _show_phrasebook(query.edit_message_text, user_id, offset=0)

    elif data.startswith("pb:page:"):
        offset = int(data.split(":")[2])
        await _show_phrasebook(query.edit_message_text, user_id, offset=offset)


async def cmd_quiz(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await get_user(user_id)
    if not user:
        await register_user(user_id)
        user = await get_user(user_id)

    count = user["quiz_count"]
    phrases = await get_random_phrases(user_id, count)

    if not phrases:
        await update.message.reply_text("Словарик пуст. Сначала сохрани несколько фраз.")
        return

    _quiz_sessions[user_id] = {
        "phrases": phrases,
        "index": 0,
        "correct": 0,
        "total": len(phrases),
    }

    await _send_quiz_question(update.message.reply_text, user_id)


async def _send_quiz_question(reply_fn, user_id: int):
    session = _quiz_sessions.get(user_id)
    if not session:
        return

    idx = session["index"]
    phrase = session["phrases"][idx]
    total = session["total"]

    await reply_fn(
        f"📝 Вопрос {idx + 1}/{total}\n\n"
        f"🇫🇮 *{phrase['original']}*\n\nКак переводится?",
        parse_mode="Markdown",
    )


async def handle_quiz_answer(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    user_id = update.effective_user.id
    session = _quiz_sessions.get(user_id)
    if not session:
        return False

    answer = update.message.text.strip()
    phrase = session["phrases"][session["index"]]
    correct = phrase["translation"]

    from rapidfuzz import fuzz
    score = fuzz.ratio(answer.lower(), correct.lower())
    is_correct = score >= 70

    if is_correct:
        session["correct"] += 1
        await update.message.reply_text(f"✅ Правильно!")
    else:
        await update.message.reply_text(f"❌ Неверно. Правильный ответ: *{correct}*", parse_mode="Markdown")

    session["index"] += 1

    if session["index"] >= session["total"]:
        correct_count = session["correct"]
        total = session["total"]
        del _quiz_sessions[user_id]
        emoji = "🔥" if correct_count == total else "💪" if correct_count >= total // 2 else "📖"
        await update.message.reply_text(
            f"{emoji} Квиз завершён!\nРезультат: {correct_count}/{total}"
        )
    else:
        await _send_quiz_question(update.message.reply_text, user_id)

    return True


async def cmd_export(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    phrases = await export_phrasebook(user_id)

    if not phrases:
        await update.message.reply_text("Словарик пуст.")
        return

    lines = [f"Словарик — {datetime.now().strftime('%Y-%m-%d')}\n"]
    for i, p in enumerate(phrases, 1):
        date = p["saved_at"][:10] if p["saved_at"] else ""
        lines.append(f"{i}. {p['original']}\n   → {p['translation']}  [{date}]\n")

    content = "\n".join(lines).encode("utf-8")
    buf = io.BytesIO(content)
    buf.name = "phrasebook.txt"

    await update.message.reply_document(
        document=buf,
        filename="phrasebook.txt",
        caption=f"📚 Словарик: {len(phrases)} фраз",
    )
