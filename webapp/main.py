import asyncio
import io
import json
import logging
import os
import re
import sys
from pathlib import Path

from num2words import num2words as _num2words

LANG_TO_NUM2WORDS = {
    "fi": "fi", "ru": "ru", "en": "en", "de": "de",
    "es": "es", "fr": "fr", "pt": "pt_PT", "uk": "uk",
}

def convert_numbers(text: str, lang: str) -> str:
    """Replace digits with words in the given language."""
    n2w_lang = LANG_TO_NUM2WORDS.get(lang.lower().split("-")[0], "en")
    def replace(m):
        try:
            return _num2words(int(m.group()), lang=n2w_lang)
        except Exception:
            return m.group()
    return re.sub(r'\b\d+\b', replace, text)

import uvicorn
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse

sys.path.insert(0, str(Path(__file__).parent.parent))

from openai import AsyncOpenAI
from services.transcriber import transcribe
from services.translator import translate
from database.db import init_db, save_phrase
from config import OPENAI_API_KEY

_openai = AsyncOpenAI(api_key=OPENAI_API_KEY)
ALLOWED_VOICES = {"alloy", "echo", "fable", "onyx", "nova", "shimmer"}

logger = logging.getLogger(__name__)

app = FastAPI()

STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/")
async def index():
    return FileResponse(str(STATIC_DIR / "index.html"))


@app.get("/tts")
async def tts(text: str = Query(...), voice: str = Query("nova"), lang: str = Query("ru")):
    if voice not in ALLOWED_VOICES:
        voice = "nova"
    processed = convert_numbers(text[:4096], lang)
    response = await _openai.audio.speech.create(
        model="tts-1",
        voice=voice,
        input=processed,
    )
    audio_bytes = response.content

    return StreamingResponse(
        io.BytesIO(audio_bytes),
        media_type="audio/mpeg",
        headers={"Cache-Control": "no-cache"},
    )


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    user_id = None
    target_lang = "FI"

    try:
        init_msg = await websocket.receive_text()
        params = json.loads(init_msg)
        user_id = params.get("user_id")
        target_lang = params.get("target_lang", "FI")

        await websocket.send_text(json.dumps({"type": "ready"}))

        while True:
            msg = await websocket.receive()

            # Текстовое сообщение — смена языка
            if msg["type"] == "websocket.receive" and msg.get("text"):
                try:
                    cmd = json.loads(msg["text"])
                    if cmd.get("type") == "set_lang":
                        target_lang = cmd["lang"]
                except Exception:
                    pass
                continue

            data = msg.get("bytes") or b""
            if not data:
                continue

            meta_end = data.find(b"\n")
            if meta_end == -1:
                continue

            meta = json.loads(data[:meta_end].decode())
            audio_bytes = data[meta_end + 1:]
            button = meta.get("button", "ru")
            mime = meta.get("mime", "")

            print(f"Received audio: total={len(data)}b, audio={len(audio_bytes)}b, mime={mime}, button={button}", flush=True)

            if len(audio_bytes) < 50:
                await websocket.send_text(json.dumps({"type": "error", "message": "Аудио не записалось — нет доступа к микрофону?"}))
                continue

            if button == "ru":
                whisper_lang = "ru"
                translate_to = target_lang
                auto_save = False
            else:
                whisper_lang = target_lang.lower().split("-")[0]
                translate_to = "RU"
                auto_save = True

            await websocket.send_text(json.dumps({"type": "processing"}))

            try:
                transcript = await transcribe(audio_bytes, language=whisper_lang, mime_type=mime)
                if not transcript:
                    await websocket.send_text(json.dumps({"type": "error", "message": "Речь не распознана"}))
                    continue

                translated, _ = translate(transcript, translate_to)

                await websocket.send_text(json.dumps({
                    "type": "result",
                    "button": button,
                    "translation": translated,
                    "original": transcript,
                }))

                if auto_save and user_id:
                    try:
                        await save_phrase(int(user_id), transcript, translated, target_lang)
                    except Exception as e:
                        logger.warning(f"Auto-save failed: {e}")

            except Exception as e:
                logger.error(f"Processing error: {e}")
                await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))

    except WebSocketDisconnect:
        pass
    except Exception as e:
        logger.error(f"WebSocket error: {e}")


if __name__ == "__main__":
    asyncio.run(init_db())
    uvicorn.run(app, host="0.0.0.0", port=8000)
