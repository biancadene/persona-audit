"""Text helpers shared by both checks."""

import re
import unicodedata


def norm(text):
    """Lowercase, strip accents and unify apostrophes, so patterns can be
    written once without accents."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower().replace("’", "'")


_SENTENCE_END = re.compile(r"(?<=[.!?;])\s+")


def sentences(text):
    """Split normalized text into rough sentences."""
    return [s for s in _SENTENCE_END.split(text) if s.strip()]
