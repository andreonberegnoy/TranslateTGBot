import os
from dotenv import load_dotenv

load_dotenv()

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
DEEPL_API_KEY = os.getenv("DEEPL_API_KEY", "")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "")
WEBAPP_URL = os.getenv("WEBAPP_URL", "")

SUPPORTED_LANGUAGES = {
    "FI": "🇫🇮 Finnish",
    "EN-GB": "🇬🇧 English",
    "DE": "🇩🇪 German",
    "ES": "🇪🇸 Spanish",
    "FR": "🇫🇷 French",
    "PT-PT": "🇵🇹 Portuguese",
    "UK": "🇺🇦 Ukrainian",
}

FORMALITY_OPTIONS = {
    "default": "Стандартно",
    "more_formal": "Официально",
    "more_informal": "Неофициально",
}

VAD_PAUSE_OPTIONS = {
    800: "0.8 сек",
    1500: "1.5 сек",
    2500: "2.5 сек",
    3500: "3.5 сек",
}

QUIZ_COUNT_OPTIONS = [5, 10, 15, 20]

WORD_HOUR_OPTIONS = [7, 8, 9, 10, 11, 12, 18, 21]

TRANSLATE_INDICATOR = {
    "FI": "◌ Käännetään...",
    "EN-GB": "◌ Translating...",
    "DE": "◌ Übersetzen...",
    "ES": "◌ Traduciendo...",
    "FR": "◌ Traduction...",
    "PT-PT": "◌ Traduzindo...",
    "UK": "◌ Перекладаю...",
    "RU": "◌ Перевожу...",
}

MAX_RECORDING_SECONDS = 90
DAILY_WORD_HOUR_DEFAULT = 9
VAD_PAUSE_DEFAULT = 1500
QUIZ_COUNT_DEFAULT = 10
