_cache: dict[int, dict] = {}


def store(message_id: int, original: str, translation: str, source_lang: str):
    _cache[message_id] = {
        "original": original,
        "translation": translation,
        "source_lang": source_lang,
    }


def get(message_id: int) -> dict | None:
    return _cache.get(message_id)


def remove(message_id: int):
    _cache.pop(message_id, None)
