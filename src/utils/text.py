import re
import unicodedata


def clean_whitespace(text: str) -> str:
    if not text:
        return ""
    return " ".join(text.split()).strip()


def strip_accents(text: str) -> str:
    if not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFD", text)
    text = "".join(ch for ch in text if unicodedata.category(ch) != "Mn")
    return unicodedata.normalize("NFC", text)


def normalize_text(text: str) -> str:
    text = clean_whitespace(text)
    text = strip_accents(text).lower()
    text = re.sub(r"\s+", " ", text).strip()
    return text

