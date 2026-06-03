import aiosqlite
from datetime import datetime, timezone
from config import DAILY_WORD_HOUR_DEFAULT, VAD_PAUSE_DEFAULT, QUIZ_COUNT_DEFAULT

DB_PATH = "translate_bot.db"


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                user_id       INTEGER PRIMARY KEY,
                target_lang   TEXT DEFAULT 'FI',
                formality     TEXT DEFAULT 'default',
                word_hour     INTEGER DEFAULT 9,
                vad_pause_ms  INTEGER DEFAULT 1500,
                quiz_count    INTEGER DEFAULT 10,
                word_index    INTEGER DEFAULT 0,
                created_at    TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS phrasebook (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER,
                original    TEXT,
                translation TEXT,
                source_lang TEXT,
                saved_at    TEXT
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS weekly_words (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER,
                word        TEXT,
                translation TEXT,
                week_num    INTEGER,
                year        INTEGER
            )
        """)
        await db.commit()


async def get_user(user_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)) as cur:
            row = await cur.fetchone()
            return dict(row) if row else None


async def register_user(user_id: int):
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            """INSERT OR IGNORE INTO users
               (user_id, target_lang, formality, word_hour, vad_pause_ms, quiz_count, word_index, created_at)
               VALUES (?, 'FI', 'default', ?, ?, ?, 0, ?)""",
            (user_id, DAILY_WORD_HOUR_DEFAULT, VAD_PAUSE_DEFAULT, QUIZ_COUNT_DEFAULT, now),
        )
        await db.commit()


async def update_user(user_id: int, **kwargs):
    if not kwargs:
        return
    fields = ", ".join(f"{k} = ?" for k in kwargs)
    values = list(kwargs.values()) + [user_id]
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE users SET {fields} WHERE user_id = ?", values)
        await db.commit()


async def save_phrase(user_id: int, original: str, translation: str, source_lang: str):
    now = datetime.now(timezone.utc).isoformat()
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO phrasebook (user_id, original, translation, source_lang, saved_at) VALUES (?, ?, ?, ?, ?)",
            (user_id, original, translation, source_lang, now),
        )
        await db.commit()

    iso = datetime.now(timezone.utc).isocalendar()
    await add_weekly_word(user_id, original, translation, iso.week, iso.year)


async def add_weekly_word(user_id: int, word: str, translation: str, week_num: int, year: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO weekly_words (user_id, word, translation, week_num, year) VALUES (?, ?, ?, ?, ?)",
            (user_id, word, translation, week_num, year),
        )
        await db.commit()


async def get_phrasebook(user_id: int, offset: int = 0, limit: int = 5) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM phrasebook WHERE user_id = ? ORDER BY saved_at DESC LIMIT ? OFFSET ?",
            (user_id, limit, offset),
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def count_phrasebook(user_id: int) -> int:
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT COUNT(*) FROM phrasebook WHERE user_id = ?", (user_id,)) as cur:
            row = await cur.fetchone()
            return row[0] if row else 0


async def delete_phrase(phrase_id: int, user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM phrasebook WHERE id = ? AND user_id = ?", (phrase_id, user_id))
        await db.commit()


async def get_random_phrases(user_id: int, count: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM phrasebook WHERE user_id = ? ORDER BY RANDOM() LIMIT ?",
            (user_id, count),
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def get_weekly_words(user_id: int, week_num: int, year: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM weekly_words WHERE user_id = ? AND week_num = ? AND year = ? ORDER BY RANDOM() LIMIT 5",
            (user_id, week_num, year),
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def get_all_users() -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM users") as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]


async def export_phrasebook(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM phrasebook WHERE user_id = ? ORDER BY saved_at ASC",
            (user_id,),
        ) as cur:
            rows = await cur.fetchall()
            return [dict(r) for r in rows]
