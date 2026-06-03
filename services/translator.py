import deepl
from config import DEEPL_API_KEY

_client = deepl.Translator(DEEPL_API_KEY)

FORMALITY_MAP = {
    "default": deepl.Formality.DEFAULT,
    "more_formal": deepl.Formality.MORE,
    "more_informal": deepl.Formality.LESS,
}

FORMALITY_SUPPORTED = {"DE", "FR", "ES", "PT-PT", "IT", "NL", "PL", "RU"}


def translate(text: str, target_lang: str, formality: str = "default") -> tuple[str, str]:
    """Returns (translated_text, detected_source_lang)."""
    kwargs = {"source_lang": None, "target_lang": target_lang}

    if target_lang in FORMALITY_SUPPORTED:
        kwargs["formality"] = FORMALITY_MAP.get(formality, deepl.Formality.DEFAULT)

    result = _client.translate_text(text, **kwargs)

    if isinstance(result, list):
        translated = " ".join(r.text for r in result)
        detected = result[0].detected_source_lang if result else ""
    else:
        translated = result.text
        detected = result.detected_source_lang

    return translated, detected


def translate_chunks(text: str, target_lang: str, formality: str = "default") -> tuple[str, str]:
    """Split long text into 3000-char chunks and translate each."""
    if len(text) <= 3000:
        return translate(text, target_lang, formality)

    chunks = [text[i:i+3000] for i in range(0, len(text), 3000)]
    parts = []
    detected = ""
    for chunk in chunks:
        translated, det = translate(chunk, target_lang, formality)
        parts.append(translated)
        if not detected:
            detected = det

    return "\n".join(parts), detected
