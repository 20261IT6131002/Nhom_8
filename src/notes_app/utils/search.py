"""Pure helpers for safe MySQL full-text search and result snippets (ORG-04)."""

from __future__ import annotations

import re
import unicodedata

_BOOLEAN_SPECIALS = re.compile(r'([+\-<>~*()"@\\])')


def build_boolean_query(keyword: str, min_token_size: int = 3) -> str | None:
    """Escape Boolean-mode operators and add a prefix wildcard to each term.

    Return ``None`` when every term is shorter than MySQL's minimum token size;
    callers should use the escaped LIKE fallback for those searches.
    """
    terms = keyword.split()
    if not terms or not any(sum(char.isalnum() for char in term) >= min_token_size for term in terms):
        return None
    escaped_terms = [_BOOLEAN_SPECIALS.sub(lambda match: "\\" + match.group(1), term) for term in terms]
    return " ".join(f"{term}*" for term in escaped_terms)


def escape_like(value: str) -> str:
    """Escape LIKE wildcards using ``!`` as the SQL ESCAPE character."""
    return value.replace("!", "!!").replace("%", "!%").replace("_", "!_").replace("\\", "!\\")


def _fold_diacritics(value: str) -> str:
    return "".join(ch for ch in unicodedata.normalize("NFD", value.casefold()) if not unicodedata.combining(ch))


def make_snippet(content: str, keyword: str, width: int = 180) -> str:
    """Return a compact excerpt around a case/diacritic-insensitive match.

    The function is pure and returns plain text so a list widget can render the
    excerpt and apply its own text tag to the matching range.
    """
    text = content or ""
    if width <= 0:
        return ""
    term = keyword.strip()
    if not term or len(text) <= width:
        return text[:width] + ("…" if len(text) > width else "")
    folded_text, folded_term = _fold_diacritics(text), _fold_diacritics(term)
    index = folded_text.find(folded_term)
    if index < 0:
        return text[: max(0, width - 1)] + "…"
    start = max(0, index - (width // 3))
    end = min(len(text), start + width)
    if start and not text[start - 1].isspace():
        next_space = text.find(" ", start, min(len(text), start + 30))
        if next_space >= 0:
            start = next_space + 1
            end = min(len(text), start + width)
    if end < len(text) and not text[end - 1].isspace():
        previous_space = text.rfind(" ", max(start, end - 30), end)
        if previous_space > start:
            end = previous_space
    excerpt = text[start:end].strip()
    return ("…" if start else "") + excerpt + ("…" if end < len(text) else "")
