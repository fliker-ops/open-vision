"""Wake-word detection on transcripts (fuzzy, accent- and punctuation-tolerant)."""

from __future__ import annotations

import difflib
import re
import unicodedata


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", text).split())


def strip_wake_word(text: str, wake_words: list[str], cutoff: float = 0.8) -> str | None:
    """If ``text`` starts with a wake word, return the rest of the command; else ``None``.

    "Visión, ábreme Spotify" -> "ábreme Spotify". Tolerates STT typos ("bision", "vission").
    """
    words = text.strip().split()
    norm_words = [normalize(w) for w in words]
    for wake in sorted(wake_words, key=lambda w: -len(w.split())):
        target = normalize(wake)
        n = len(target.split())
        for start in range(min(3, len(words))):  # allow a filler word: "oye visión ..."
            candidate = " ".join(w for w in norm_words[start:start + n] if w)
            if candidate and difflib.SequenceMatcher(None, candidate, target).ratio() >= cutoff:
                rest = " ".join(words[start + n:]).lstrip(",.:;!¡?¿ ")
                return rest
    return None
