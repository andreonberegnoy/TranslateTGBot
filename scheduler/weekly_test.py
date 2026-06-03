import logging
from datetime import datetime, timezone
from telegram.ext import ContextTypes
from database.db import get_all_users, get_weekly_words

logger = logging.getLogger(__name__)
_weekly_sessions: dict[int, dict] = {}


async def send_weekly_test(context: ContextTypes.DEFAULT_TYPE):
    iso = datetime.now(timezone.utc).isocalendar()
    users = await get_all_users()

    for user in users:
        user_id = user["user_id"]
        words = await get_weekly_words(user_id, iso.week, iso.year)

        if not words:
            continue

        _weekly_sessions[user_id] = {
            "phrases": words,
            "index": 0,
            "correct": 0,
            "total": len(words),
        }

        try:
            await context.bot.send_message(
                user_id,
                f"📅 *Еженедельный тест*\n\nПроверим {len(words)} слов этой недели!",
                parse_mode="Markdown",
            )
            await _send_weekly_question(context, user_id)
        except Exception as e:
            logger.warning(f"Ошибка еженедельного теста для {user_id}: {e}")


async def _send_weekly_question(context: ContextTypes.DEFAULT_TYPE, user_id: int):
    session = _weekly_sessions.get(user_id)
    if not session:
        return

    idx = session["index"]
    phrase = session["phrases"][idx]
    total = session["total"]

    await context.bot.send_message(
        user_id,
        f"📝 Вопрос {idx + 1}/{total}\n\n🇫🇮 *{phrase['word']}*\n\nКак переводится?",
        parse_mode="Markdown",
    )


async def handle_weekly_answer(user_id: int, answer: str, context: ContextTypes.DEFAULT_TYPE) -> bool:
    session = _weekly_sessions.get(user_id)
    if not session:
        return False

    phrase = session["phrases"][session["index"]]
    correct = phrase["translation"]

    from rapidfuzz import fuzz
    is_correct = fuzz.ratio(answer.lower(), correct.lower()) >= 70

    if is_correct:
        session["correct"] += 1
        await context.bot.send_message(user_id, "✅ Правильно!")
    else:
        await context.bot.send_message(user_id, f"❌ Неверно. Правильный ответ: *{correct}*", parse_mode="Markdown")

    session["index"] += 1

    if session["index"] >= session["total"]:
        c = session["correct"]
        t = session["total"]
        del _weekly_sessions[user_id]
        emoji = "🔥" if c == t else "💪" if c >= t // 2 else "📖"
        await context.bot.send_message(user_id, f"{emoji} Тест завершён! Результат: {c}/{t}")
        return True

    await _send_weekly_question(context, user_id)
    return True
