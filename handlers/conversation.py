from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo
from telegram.ext import ContextTypes
from database.db import get_user, register_user
from config import WEBAPP_URL


async def cmd_chat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user = await get_user(user_id)
    if not user:
        await register_user(user_id)
        user = await get_user(user_id)

    if not WEBAPP_URL:
        await update.message.reply_text(
            "Mini App не настроен. Укажи WEBAPP_URL в .env файле."
        )
        return

    target = user["target_lang"]
    vad_ms = user["vad_pause_ms"]
    url = f"{WEBAPP_URL}?target={target}&vad={vad_ms}"

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🎙 Открыть переводчик", web_app=WebAppInfo(url=url))]
    ])

    await update.message.reply_text(
        "Нажми кнопку чтобы открыть режим разговора.\n\n"
        "• Удерживай *RU* — говоришь ты по-русски\n"
        "• Удерживай *FI* — говорит собеседник по-фински\n"
        "• Финские фразы сохраняются автоматически в словарик",
        reply_markup=keyboard,
        parse_mode="Markdown",
    )
