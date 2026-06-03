# Translate TG-BOT — Project Reference

Telegram-бот для перевода RU↔FI (и других языков) с Mini App для живого разговора.

---

## Stack

| Компонент | Технология |
|---|---|
| Bot framework | python-telegram-bot 22.x (async) |
| Translation | DeepL Python SDK |
| Transcription | OpenAI Whisper API (`whisper-1`) |
| TTS | OpenAI TTS API (`tts-1`) |
| PDF extraction | pdfplumber |
| Image OCR | pytesseract + Pillow (требует Tesseract binary) |
| Audio conversion | ffmpeg (системный бинарник) |
| Number→words | num2words (fi, ru, en, de, es, fr, pt, uk) |
| Database | SQLite + aiosqlite |
| Scheduler | APScheduler (через PTB JobQueue) |
| Mini App backend | FastAPI + WebSocket + uvicorn |
| Mini App frontend | Vanilla JS + Telegram WebApp SDK |
| Config | python-dotenv |
| Fuzzy matching (quiz) | rapidfuzz |

---

## Структура проекта

```
/root/bots/translate-bot/          ← VPS путь
/Users/andrii/Desktop/Cloude Projects/Translate TG-BOT/  ← локальный путь

├── bot.py                  # Точка входа, регистрация хендлеров
├── config.py               # Константы, языки, голоса TTS
├── handlers/
│   ├── text.py             # Текст → перевод (+ авто-флип если FI→FI)
│   ├── audio.py            # Голос/аудио → Whisper → 2 сообщения (транскрипция + перевод)
│   ├── document.py         # PDF/JPEG → OCR → перевод
│   ├── settings.py         # /settings inline-меню (язык, формальность, время, VAD, квиз)
│   ├── phrasebook.py       # /phrasebook, /quiz, /export
│   ├── conversation.py     # /chat → кнопка Mini App
│   └── save_cache.py       # In-memory кэш для callback_data (лимит Telegram 64 байта)
├── services/
│   ├── translator.py       # DeepL wrapper: translate(), translate_chunks()
│   ├── transcriber.py      # Whisper: ffmpeg pipe → mp3 → API
│   └── extractor.py        # PDF: pdfplumber, Image: pytesseract
├── scheduler/
│   ├── daily_word.py       # Слово дня: check_and_send_daily_words() каждый час
│   └── weekly_test.py      # Воскресный тест 10:00 UTC
├── database/
│   └── db.py               # SQLite: users, phrasebook, weekly_words
├── webapp/
│   ├── main.py             # FastAPI: GET /tts, WebSocket /ws
│   └── static/
│       ├── index.html
│       ├── app.js          # Hold-to-talk, VAD, TTS playback, settings
│       └── style.css       # Expo design system (dark)
└── data/
    └── finnish_words.json  # ~80 слов A0→A2
```

---

## .env переменные

```bash
TELEGRAM_BOT_TOKEN=   # @BotFather → /newbot
DEEPL_API_KEY=        # deepl.com/pro-api (free: 500k символов/мес)
OPENAI_API_KEY=       # platform.openai.com/api-keys (Whisper + TTS)
WEBAPP_URL=           # HTTPS URL Mini App (Cloudflare tunnel, меняется при рестарте)
```

---

## Database schema

```sql
users (user_id PK, target_lang='FI', formality='default',
       word_hour=9, vad_pause_ms=1500, quiz_count=10, word_index=0, created_at)

phrasebook (id PK, user_id, original, translation, source_lang, saved_at)

weekly_words (id PK, user_id, word, translation, week_num, year)
```

---

## Команды бота

| Команда | Действие |
|---|---|
| `/start` | Регистрация + приветствие |
| `/settings` | Язык, формальность, время слова, VAD пауза, кол-во слов в квизе |
| `/word` | Слово дня прямо сейчас (только текущему пользователю) |
| `/phrasebook` | Словарик (по 5, пагинация, удаление) |
| `/quiz` | Флэшкарты из словарика (rapidfuzz, порог 70%) |
| `/export` | Выгрузить словарик в .txt |
| `/chat` | Открыть Mini App + кнопка-меню рядом с полем ввода |
| `/help` | Список возможностей |

---

## Ключевая логика

### Авто-детект языка (text.py, audio.py)
DeepL `source_lang=None` → автодетект. Если `detected == target_lang` → переводим на RU вместо целевого. Пример: финский текст при target=FI → переводится на RU.

### Голосовые сообщения (audio.py)
1. Скачать → bytes
2. ffmpeg `pipe:0 → pipe:1` конвертирует любой формат (opus, ogg, m4a, mp4) в mp3
3. Whisper → транскрипция
4. DeepL → перевод
5. Два отдельных сообщения: транскрипция | перевод + кнопка ⭐

### save_cache (handlers/save_cache.py)
Telegram ограничивает callback_data до 64 байт. Полный текст хранится в памяти, кнопка содержит только `save|{message_id}`.

### Планировщик слова дня
Запускается каждый час. Проверяет `user.word_hour == current_utc_hour` и не отправлял ли сегодня (`_sent_today` dict). Отправляет только нужным пользователям.

---

## Mini App (webapp/)

### WebSocket протокол
**Client → Server (binary):**
```
JSON_META\naudio_bytes
{"button":"ru","mime":"audio/mp4"}\n<audio_bytes>
```

**Server → Client (text JSON):**
```json
{"type":"ready"}
{"type":"processing"}
{"type":"result","button":"ru","translation":"...","original":"..."}
{"type":"error","message":"..."}
```

**Text message (смена языка):**
```json
{"type":"set_lang","lang":"FI"}
```

### TTS эндпоинт
```
GET /tts?text=...&voice=onyx&lang=fi
→ audio/mpeg stream
```
Числа конвертируются в слова через `num2words` перед отправкой в OpenAI.

### localStorage ключи (Mini App настройки)
- `voice_me` — голос для моих реплик (default: nova)
- `voice_other` — голос собеседника (default: onyx)
- `autoplay` — "on"/"off" автопроигрывание
- `buttons_swap` — "on"/"off" RU справа (default: on)

### Hold-to-talk
- `touchstart/mousedown` → запись
- `touchend/mouseup` → стоп + отправка
- VAD: Web Audio API, порог RMS=8, пауза из `vad_pause_ms` настроек
- Лимит: 90 сек
- MediaRecorder без timeslice (важно для iOS, иначе фрагментированный MP4)

---

## Деплой на VPS (89.167.8.250, root)

### Systemd сервисы
```bash
systemctl status translate-bot      # Telegram бот
systemctl status translate-webapp   # FastAPI сервер (порт 8000)
systemctl status translate-tunnel   # Cloudflare tunnel → 8000
```

### Обновление кода
```bash
# С локальной машины:
rsync -avz --exclude='.env' --exclude='*.db' --exclude='*.log' --exclude='__pycache__' \
  -e ssh . root@89.167.8.250:/root/bots/translate-bot/

# На сервере:
systemctl restart translate-bot translate-webapp
```

### После рестарта translate-tunnel
URL меняется. Нужно:
```bash
# Посмотреть новый URL:
grep -o 'https://[a-z0-9-]*\.trycloudflare\.com' /root/bots/translate-bot/tunnel.log | tail -1

# Обновить .env:
sed -i 's|WEBAPP_URL=.*|WEBAPP_URL=https://NEW_URL.trycloudflare.com|' /root/bots/translate-bot/.env

# Перезапустить бота (чтобы подтянул новый URL):
systemctl restart translate-bot
```

### Логи
```bash
tail -f /root/bots/translate-bot/bot.log
tail -f /root/bots/translate-bot/webapp.log
tail -f /root/bots/translate-bot/tunnel.log
```

### Системные зависимости (уже установлены)
```bash
tesseract-ocr tesseract-ocr-rus tesseract-ocr-fin ffmpeg
```

### Python окружение
```bash
/root/bots/translate-bot/venv/  # virtualenv Python 3.12
# Конфликт: openai==1.57.0 + httpx==0.27.2 (не обновлять без проверки)
```

---

## Известные особенности

1. **iOS MediaRecorder** — без timeslice (`mediaRecorder.start()` без аргумента), иначе фрагментированный MP4 не читается ffmpeg
2. **Cloudflare quick-tunnel** — URL меняется при рестарте сервиса. Для постоянного URL нужен named tunnel с доменом
3. **openai + httpx версии** — зафиксированы на 1.57.0 + 0.27.2, конфликт с httpx 0.28+
4. **Swap полон** (2GB/2GB) — при нагрузке возможны OOM. Мониторить `free -h`
5. **save_cache** — in-memory, не переживает рестарт бота. Старые кнопки "Сохранить" перестают работать
6. **DeepL formality** — поддерживается только для DE, FR, ES, PT-PT, IT, NL, PL, RU (не FI)
7. **TTS числа** — конвертируются через num2words. Язык определяется по кнопке: RU→целевой язык, FI→"ru"
