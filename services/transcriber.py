import asyncio
import io
import logging
from openai import AsyncOpenAI
from config import OPENAI_API_KEY

_client = AsyncOpenAI(api_key=OPENAI_API_KEY)
logger = logging.getLogger(__name__)

MIME_TO_FMT = {
    "audio/webm": "webm",
    "audio/webm;codecs=opus": "webm",
    "audio/ogg": "ogg",
    "audio/ogg;codecs=opus": "ogg",
    "audio/mp4": "mp4",
    "video/mp4": "mp4",
    "audio/mpeg": "mp3",
    "audio/wav": "wav",
    "audio/x-m4a": "mp4",
}


async def _to_mp3_bytes(audio_bytes: bytes, mime: str = "") -> bytes:
    fmt = MIME_TO_FMT.get(mime.split(";")[0].strip().lower(), "")
    input_args = ["-f", fmt] if fmt else []

    cmd = ["ffmpeg", "-y"] + input_args + [
        "-i", "pipe:0",
        "-ar", "16000", "-ac", "1", "-b:a", "64k",
        "-f", "mp3", "pipe:1",
    ]

    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    mp3_bytes, stderr = await proc.communicate(input=audio_bytes)

    if proc.returncode != 0:
        logger.error(f"ffmpeg error: {stderr.decode()[-500:]}")
        raise RuntimeError("Не удалось конвертировать аудио")

    return mp3_bytes


async def transcribe(audio_bytes: bytes, language: str | None = None,
                     mime_type: str | None = None) -> str:
    mp3_bytes = await _to_mp3_bytes(audio_bytes, mime=mime_type or "")

    buf = io.BytesIO(mp3_bytes)
    buf.name = "audio.mp3"

    kwargs = {"model": "whisper-1", "file": buf}
    if language:
        kwargs["language"] = language.lower()

    result = await _client.audio.transcriptions.create(**kwargs)
    return result.text.strip()
