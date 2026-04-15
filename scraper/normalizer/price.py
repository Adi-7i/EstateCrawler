"""
Price normalization: converts Indian-format price strings to numeric INR.
"""
from __future__ import annotations

import re
from typing import Optional

# Multipliers for Indian currency suffixes
_MULTIPLIERS: dict[str, float] = {
    "crore": 1e7,
    "cr":    1e7,
    "lakh":  1e5,
    "lac":   1e5,
    "l":     1e5,
    "k":     1e3,
    "thousand": 1e3,
}

# Primary extraction pattern — handles:
#   ₹85 Lac,  ₹ 1.25 Cr,  Rs. 80 Lakh,  80L,  1.5 crore,  ₹ 45,00,000
_PRICE_RE = re.compile(
    r"(?:₹|Rs\.?|INR)?\s*"
    r"([\d,]+(?:\.\d+)?)"
    r"\s*"
    r"(crore|cr|lakh|lac|l|thousand|k)?\b",
    re.IGNORECASE,
)


def normalize_price(raw: str | None) -> Optional[float]:
    """
    Parse a price string and return numeric INR value.

    Examples:
        "₹85 Lac"       → 8_500_000.0
        "₹ 1.25 Cr"     → 12_500_000.0
        "80 Lakh"        → 8_000_000.0
        "₹ 45,00,000"   → 4_500_000.0
        "1.5 crore"      → 15_000_000.0

    Returns None if parsing fails or result is implausible.
    """
    if not raw:
        return None

    text = raw.strip()

    # Try to find suffix after the number
    m = _PRICE_RE.search(text)
    if not m:
        return None

    num_str = m.group(1).replace(",", "")
    suffix = (m.group(2) or "").lower().strip()

    # If no suffix found, check if one appears elsewhere in the string
    if not suffix:
        for key in sorted(_MULTIPLIERS.keys(), key=len, reverse=True):
            if re.search(r"\b" + re.escape(key) + r"\b", text, re.IGNORECASE):
                suffix = key
                break

    try:
        value = float(num_str)
    except ValueError:
        return None

    multiplier = _MULTIPLIERS.get(suffix, 1.0)
    result = value * multiplier

    # Sanity: Indian properties range from ~₹1L to ~₹1000Cr
    if result < 100_000 or result > 100_000_000_000:
        return None

    return result


def extract_price_raw(text: str) -> Optional[str]:
    """Extract the raw price substring from a larger text block."""
    pattern = re.compile(
        r"(?:₹|Rs\.?|INR)\s*[\d,\.]+\s*(?:crore|cr|lakh|lac|l|k)?",
        re.IGNORECASE,
    )
    m = pattern.search(text)
    return m.group(0).strip() if m else None
