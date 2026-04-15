"""
Area normalization: converts area strings to (value, unit) tuples.
"""
from __future__ import annotations

import re
from typing import Optional

from scraper.models.enums import AreaUnit

_AREA_RE = re.compile(
    r"([\d,]+(?:\.\d+)?)\s*"
    r"(sq\.?\s*(?:ft\.?|feet|meter|metre|m|yd\.?|yards?|yard)|sqft|sqm|sft|sq\.?mt|acres?|bigha)",
    re.IGNORECASE,
)

# Aliases → canonical unit
_UNIT_MAP: dict[str, AreaUnit] = {
    "sqft": AreaUnit.SQFT,
    "sft": AreaUnit.SQFT,
    "sq ft": AreaUnit.SQFT,
    "sq. ft": AreaUnit.SQFT,
    "sq.ft": AreaUnit.SQFT,
    "square feet": AreaUnit.SQFT,
    "sq feet": AreaUnit.SQFT,
    "sqm": AreaUnit.SQMT,
    "sq m": AreaUnit.SQMT,
    "sq.m": AreaUnit.SQMT,
    "sq mt": AreaUnit.SQMT,
    "sq. mt": AreaUnit.SQMT,
    "sq meter": AreaUnit.SQMT,
    "sq metre": AreaUnit.SQMT,
    "square meter": AreaUnit.SQMT,
    "sqyd": AreaUnit.SQYD,
    "sq yd": AreaUnit.SQYD,
    "sq yard": AreaUnit.SQYD,
    "sq yards": AreaUnit.SQYD,
    "sq. yard": AreaUnit.SQYD,
    "sq. yards": AreaUnit.SQYD,
    "square yard": AreaUnit.SQYD,
    "square yards": AreaUnit.SQYD,
    "acres": AreaUnit.ACRES,
    "acre": AreaUnit.ACRES,
}


def _parse_unit(raw_unit: str) -> AreaUnit:
    normalized = re.sub(r"\s+", " ", raw_unit.lower().strip(" ."))
    for alias, unit in sorted(_UNIT_MAP.items(), key=lambda x: -len(x[0])):
        if normalized.startswith(alias) or alias in normalized:
            return unit
    return AreaUnit.UNKNOWN


def normalize_area(raw: str | None) -> tuple[Optional[float], Optional[str]]:
    """
    Parse an area string and return (numeric_value, unit_string).

    Examples:
        "1,250 sqft"      → (1250.0, "sqft")
        "116 sq m"        → (116.0, "sqm")
        "150 sq. yards"   → (150.0, "sqyd")

    Returns (None, None) if parsing fails.
    """
    if not raw:
        return None, None

    m = _AREA_RE.search(raw)
    if not m:
        return None, None

    try:
        value = float(m.group(1).replace(",", ""))
    except ValueError:
        return None, None

    unit = _parse_unit(m.group(2))
    return value, unit.value
