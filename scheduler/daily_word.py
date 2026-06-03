import json
import logging
from pathlib import Path
from telegram.ext import ContextTypes
from database.db import get_all_users, update_user, add_weekly_word
from datetime import datetime, timezone

_sent_today: dict[int, int] = {}  # user_id → hour sent

logger = logging.getLogger(__name__)
_words: list[dict] = []


def load_words():
    global _words
    path = Path(__file__).parent.parent / "data" / "finnish_words.json"
    with open(path, encoding="utf-8") as f:
        _words = json.load(f)


async def send_daily_word(context: ContextTypes.DEFAULT_TYPE):
    if not _words:
        load_words()
    users = await get_all_users()
    for user in users:
        await send_word_to_user(context, user["user_id"])


async def send_word_to_user(context: ContextTypes.DEFAULT_TYPE, user_id: int):
    if not _words:
        load_words()

    from database.db import get_user
    user = await get_user(user_id)
    if not user:
        return

    idx = user["word_index"] % len(_words)
    word_data = _words[idx]
    text = _format_word(word_data)

    try:
        from telegram import InlineKeyboardButton, InlineKeyboardMarkup
        from handlers.save_cache import store
        msg = await context.bot.send_message(user_id, text, parse_mode="Markdown")
        store(msg.message_id, word_data["word"], word_data["translation"], "FI")
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton("⭐ Сохранить в словарик", callback_data=f"save|{msg.message_id}")]
        ])
        await msg.edit_reply_markup(reply_markup=keyboard)

        iso = datetime.now(timezone.utc).isocalendar()
        await add_weekly_word(user_id, word_data["word"], word_data["translation"], iso.week, iso.year)
        await update_user(user_id, word_index=idx + 1)
    except Exception as e:
        logger.warning(f"Не удалось отправить слово пользователю {user_id}: {e}")


async def check_and_send_daily_words(context: ContextTypes.DEFAULT_TYPE):
    """Каждый час проверяем, кому из пользователей сейчас нужно отправить слово дня."""
    now = datetime.now(timezone.utc)
    current_hour = now.hour
    today = now.date()

    users = await get_all_users()
    for user in users:
        user_id = user["user_id"]
        if user["word_hour"] != current_hour:
            continue
        last_sent = _sent_today.get(user_id)
        if last_sent == today.toordinal():
            continue
        _sent_today[user_id] = today.toordinal()
        await send_word_to_user(context, user_id)


def _format_word(w: dict) -> str:
    examples = ""
    for ex in w.get("examples", []):
        examples += f"• {ex['fi']} — {ex['ru']}\n"

    return (
        f"📖 *Слово дня*\n\n"
        f"🇫🇮 *{w['word']}* [{w.get('pronunciation', '')}]\n"
        f"🇷🇺 {w['translation']} | {w.get('level', '')}\n\n"
        f"{examples.strip()}"
    )
