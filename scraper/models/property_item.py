"""
Core property data models: Scrapy Item + Pydantic validation model.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

import scrapy
from pydantic import BaseModel, Field, field_validator, model_validator

from scraper.models.enums import AreaUnit, DealerType, PropertyType


# ---------------------------------------------------------------------------
# Scrapy Item — used during pipeline flow
# ---------------------------------------------------------------------------


class PropertyItem(scrapy.Item):
    # Identity
    query = scrapy.Field()
    source_site = scrapy.Field()
    listing_url = scrapy.Field()
    canonical_url = scrapy.Field()
    property_id = scrapy.Field()

    # Core fields
    title = scrapy.Field()
    description = scrapy.Field()
    property_type = scrapy.Field()

    # Location
    city = scrapy.Field()
    locality = scrapy.Field()
    address = scrapy.Field()

    # Configuration
    bedrooms = scrapy.Field()
    bathrooms = scrapy.Field()
    balconies = scrapy.Field()

    # Area
    area_raw = scrapy.Field()
    area_value = scrapy.Field()
    area_unit = scrapy.Field()

    # Price
    price_raw = scrapy.Field()
    price_value = scrapy.Field()
    currency = scrapy.Field()

    # Extras
    amenities = scrapy.Field()
    dealer_name = scrapy.Field()
    dealer_type = scrapy.Field()
    phone_numbers = scrapy.Field()

    # Media
    images = scrapy.Field()
    floor_plan_urls = scrapy.Field()
    brochure_urls = scrapy.Field()

    # Raw data (debugging)
    jsonld = scrapy.Field()
    raw_api_payloads = scrapy.Field()

    # Metadata
    search_result = scrapy.Field()
    scraped_at = scrapy.Field()
    notes = scrapy.Field()


# ---------------------------------------------------------------------------
# Pydantic model — used for validation + final export
# ---------------------------------------------------------------------------


class PropertyData(BaseModel):
    """Validated, normalized property output object."""

    # Identity
    query: str
    source_site: str
    listing_url: str
    canonical_url: Optional[str] = None
    property_id: Optional[str] = None

    # Core
    title: Optional[str] = None
    description: Optional[str] = None
    property_type: Optional[PropertyType] = None

    # Location
    city: Optional[str] = None
    locality: Optional[str] = None
    address: Optional[str] = None

    # Configuration
    bedrooms: Optional[int] = None
    bathrooms: Optional[int] = None
    balconies: Optional[int] = None

    # Area
    area_raw: Optional[str] = None
    area_value: Optional[float] = None
    area_unit: Optional[str] = None

    # Price
    price_raw: Optional[str] = None
    price_value: Optional[float] = None
    currency: str = "INR"

    # Extras
    amenities: list[str] = Field(default_factory=list)
    dealer_name: Optional[str] = None
    dealer_type: Optional[DealerType] = None
    phone_numbers: list[str] = Field(default_factory=list)

    # Media
    images: list[str] = Field(default_factory=list)
    floor_plan_urls: list[str] = Field(default_factory=list)
    brochure_urls: list[str] = Field(default_factory=list)

    # Raw debug data
    jsonld: Optional[dict] = None
    raw_api_payloads: list[dict] = Field(default_factory=list)

    # Metadata
    search_result: Optional[dict] = None
    scraped_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    notes: list[str] = Field(default_factory=list)

    @classmethod
    def from_item(cls, item: PropertyItem) -> "PropertyData":
        """Convert Scrapy item dict to validated Pydantic model."""
        data = dict(item)
        # Remove None values to let defaults apply
        data = {k: v for k, v in data.items() if v is not None}
        return cls(**data)

    def to_export_dict(self) -> dict:
        """Serialization-ready dict for JSON export."""
        d = self.model_dump(mode="json")
        # Convert enums to their string value
        if d.get("property_type"):
            d["property_type"] = self.property_type.value if self.property_type else None
        if d.get("dealer_type"):
            d["dealer_type"] = self.dealer_type.value if self.dealer_type else None
        return d
