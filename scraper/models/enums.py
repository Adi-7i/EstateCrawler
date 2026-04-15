"""
Enumerations used across the property scraper schema.
"""
from enum import Enum


class PropertyType(str, Enum):
    APARTMENT = "apartment"
    VILLA = "villa"
    PLOT = "plot"
    HOUSE = "house"
    PENTHOUSE = "penthouse"
    STUDIO = "studio"
    BUILDER_FLOOR = "builder_floor"
    COMMERCIAL = "commercial"
    FARM_HOUSE = "farm_house"
    OTHER = "other"

    @classmethod
    def from_text(cls, text: str) -> "PropertyType":
        """Best-effort inference from free text."""
        t = text.lower()
        if any(k in t for k in ("apartment", "flat", "multistorey")):
            return cls.APARTMENT
        if "villa" in t:
            return cls.VILLA
        if "plot" in t or "land" in t:
            return cls.PLOT
        if "house" in t or "independent" in t:
            return cls.HOUSE
        if "penthouse" in t:
            return cls.PENTHOUSE
        if "studio" in t:
            return cls.STUDIO
        if "builder floor" in t or "builder-floor" in t:
            return cls.BUILDER_FLOOR
        if any(k in t for k in ("office", "shop", "commercial")):
            return cls.COMMERCIAL
        if "farm" in t:
            return cls.FARM_HOUSE
        return cls.OTHER


class DealerType(str, Enum):
    BUILDER = "builder"
    DEALER = "dealer"
    OWNER = "owner"
    AGENT = "agent"
    OTHER = "other"

    @classmethod
    def from_text(cls, text: str) -> "DealerType":
        t = text.lower()
        if "builder" in t or "developer" in t:
            return cls.BUILDER
        if "owner" in t:
            return cls.OWNER
        if "agent" in t or "broker" in t:
            return cls.AGENT
        if "dealer" in t:
            return cls.DEALER
        return cls.OTHER


class AreaUnit(str, Enum):
    SQFT = "sqft"
    SQMT = "sqm"
    SQYD = "sqyd"
    ACRES = "acres"
    UNKNOWN = "unknown"
