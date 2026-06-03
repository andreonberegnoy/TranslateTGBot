import asyncio
import logging
from datetime import time, timezone

from telegram import Update, MenuButtonWebApp, WebAppInfo
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    filters, ContextTypes,
)

from config import TELEGRAM_BOT_TOKEN, DAILY_WORD_HOUR_DEFAULT, WEBAPP_URL
from database.db import init_db, get_user, register_user
from handlers.text import handle_text, handle_save_callback, handle_toggle_formality
from handlers.audio import handle_audio
from handlers.document import handle_document
from handlers.settings import cmd_settings, settings_callback
from handlers.phrasebook import cmd_phrasebook, phrasebook_callback, cmd_quiz, handle_quiz_answer, cmd_export
from handlers.conversation import cmd_chat
from scheduler.daily_word import send_daily_word, send_word_to_user, load_words, check_and_send_daily_words
from scheduler.weekly_test import send_weekly_test, handle_weekly_answer

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger(__name__)


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    first = update.effective_user.first_name or "друг"

    user = await get_user(user_id)
    if not user:
        await register_user(user_id)

    await update.message.reply_text(
        f"Привет, {first}! 👋\n\n"
        "Я помогу тебе с переводом и изучением финского языка.\n\n"
        "Что умею:\n"
        "• Переводить текст, голосовые, PDF и фото\n"
        "• Каждый день присылаю новое финское слово\n"
        "• Сохраняю фразы в личный словарик\n"
        "• Режим живого разговора с финном — /chat\n\n"
        "Просто отправь мне что-нибудь или напиши /help"
    )


async def cmd_help(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📋 Команды:\n\n"
        "/settings — язык, формальность, время слова\n"
        "/word — слово дня прямо сейчас\n"
        "/phrasebook — личный словарик\n"
        "/quiz — флэшкарты из словарика\n"
        "/export — выгрузить словарик в файл\n"
        "/chat — живой разговор (Mini App)\n\n"
        "Что отправить:\n"
        "• Любой текст → перевод\n"
        "• Голосовое / аудио → транскрипция + перевод\n"
        "• PDF или фото → OCR + перевод"
    )


async def cmd_word(update: Update, context: ContextTypes.DEFAULT_TYPE):
    from scheduler.daily_word import send_word_to_user
    await send_word_to_user(context, update.effective_user.id)


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id

    from scheduler.weekly_test import _weekly_sessions
    if user_id in _weekly_sessions:
        handled = await handle_weekly_answer(user_id, update.message.text, context)
        if handled:
            return

    handled = await handle_quiz_answer(update, context)
    if handled:
        return

    await handle_text(update, context)


async def post_init(application):
    await init_db()
    load_words()
    if WEBAPP_URL:
        await application.bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(
                text="🎙 Переводчик",
                web_app=WebAppInfo(url=WEBAPP_URL),
            )
        )

    await application.bot.set_my_commands([
        ("start",       "Начать работу с ботом"),
        ("settings",    "Язык, формальность, время слова"),
        ("word",        "Слово дня прямо сейчас"),
        ("phrasebook",  "Личный словарик"),
        ("quiz",        "Флэшкарты из словарика"),
        ("export",      "Выгрузить словарик в файл"),
        ("chat",        "Живой разговор (Mini App)"),
        ("help",        "Список возможностей"),
    ])


def main():
    app = Application.builder().token(TELEGRAM_BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("help", cmd_help))
    app.add_handler(CommandHandler("settings", cmd_settings))
    app.add_handler(CommandHandler("word", cmd_word))
    app.add_handler(CommandHandler("phrasebook", cmd_phrasebook))
    app.add_handler(CommandHandler("quiz", cmd_quiz))
    app.add_handler(CommandHandler("export", cmd_export))
    app.add_handler(CommandHandler("chat", cmd_chat))

    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    app.add_handler(MessageHandler(filters.VOICE | filters.AUDIO | filters.VIDEO_NOTE, handle_audio))
    app.add_handler(MessageHandler(filters.Document.ALL | filters.PHOTO, handle_document))

    app.add_handler(CallbackQueryHandler(handle_save_callback, pattern=r"^save\|"))
    app.add_handler(CallbackQueryHandler(handle_toggle_formality, pattern=r"^toggle_formality$"))
    app.add_handler(CallbackQueryHandler(settings_callback, pattern=r"^settings:"))
    app.add_handler(CallbackQueryHandler(settings_callback, pattern=r"^set:"))
    app.add_handler(CallbackQueryHandler(phrasebook_callback, pattern=r"^pb:"))

    job_queue = app.job_queue
    # Одна задача на всех — каждый час проверяем, кому сейчас нужно отправить слово
    job_queue.run_repeating(
        check_and_send_daily_words,
        interval=3600,
        first=10,
        name="daily_word_check",
    )
    job_queue.run_daily(
        send_weekly_test,
        time=time(hour=10, minute=0, tzinfo=timezone.utc),
        days=(6,),
        name="weekly_test",
    )

    logger.info("Bot started")
    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
