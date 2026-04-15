"""
Text normalization: whitespace, Unicode, HTML entity cleaning.
"""
from __future__ import annotations

import html
import re
import unicodedata


_MULTI_SPACE = re.compile(r"[ \t]+")
_MULTI_NL = re.compile(r"\n{3,}")
_ZERO_WIDTH = re.compile(r"[\u200b\u200c\u200d\ufeff\u00ad]")
_NBSP = re.compile(r"\xa0")


def clean_text(text: str | None) -> str | None:
    """
    Full normalization pipeline:
    1. Unescape HTML entities (&amp; → &)
    2. Remove zero-width / invisible Unicode characters
    3. Replace non-breaking spaces with regular spaces
    4. Collapse repeated spaces and tabs
    5. Collapse 3+ newlines into 2
    6. Strip leading/trailing whitespace
    7. NFC Unicode normalization
    """
    if not text:
        return None
    text = html.unescape(text)
    text = _ZERO_WIDTH.sub("", text)
    text = _NBSP.sub(" ", text)
    text = _MULTI_SPACE.sub(" ", text)
    text = _MULTI_NL.sub("\n\n", text)
    text = text.strip()
    text = unicodedata.normalize("NFC", text)
    return text or None


def clean_list(items: list[str] | None) -> list[str]:
    """Clean each item in a list and remove empty results."""
    if not items:
        return []
    result = []
    for item in items:
        cleaned = clean_text(str(item))
        if cleaned:
            result.append(cleaned)
    return result


def first_non_empty(*values: str | None) -> str | None:
    """Return first truthy cleaned value from candidates."""
    for v in values:
        c = clean_text(v)
        if c:
            return c
    return None
