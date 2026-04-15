"""
Property item validator.

Runs post-extraction validation and sanity checks on PropertyData objects.
Attaches warnings to item.notes rather than hard-failing, so partial
extractions are preserved.
"""
from __future__ import annotations

import re
from urllib.parse import urlparse

from scraper.models.property_item import PropertyData
from scraper.utils.logging import get_logger

logger = get_logger(__name__)

_URL_RE = re.compile(r"^https?://[^\s/$.?#].[^\s]*$")


class PropertyValidator:

    def validate(self, data: PropertyData) -> tuple[PropertyData, list[str]]:
        """
        Validate a PropertyData object in-place.

        Returns:
            (data, warnings) — warnings is the list of new notes added.
        """
        warnings: list[str] = []

        # Core field presence
        if not data.title:
            warnings.append("warn:missing_title")
        if not data.listing_url:
            warnings.append("error:missing_listing_url")
        if not data.price_raw and not data.price_value:
            warnings.append("warn:no_price_data")
        if not data.bedrooms:
            warnings.append("warn:no_bedroom_count")
        if not data.images:
            warnings.append("warn:no_images")

        # Image URL validation
        valid_images = [u for u in data.images if self._is_valid_url(u)]
        removed = len(data.images) - len(valid_images)
        if removed:
            warnings.append(f"warn:removed_{removed}_invalid_image_urls")
        data.images = valid_images

        # Floor plan / brochure URL validation
        data.floor_plan_urls = [u for u in data.floor_plan_urls if self._is_valid_url(u)]
        data.brochure_urls = [u for u in data.brochure_urls if self._is_valid_url(u)]

        # Numeric sanity
        if data.price_value is not None:
            if data.price_value < 100_000:
                warnings.append(f"warn:price_too_low:{data.price_value:.0f}")
            elif data.price_value > 1_000_000_000_000:
                warnings.append(f"warn:price_too_high:{data.price_value:.0f}")

        if data.area_value is not None and data.area_value <= 0:
            warnings.append("warn:invalid_area_value")

        if data.bedrooms is not None and data.bedrooms > 20:
            warnings.append(f"warn:suspicious_bedrooms:{data.bedrooms}")

        # Attach new warnings to existing notes
        existing = set(data.notes)
        data.notes = data.notes + [w for w in warnings if w not in existing]

        if warnings:
            logger.debug(
                "validator.warnings",
                url=data.listing_url,
                warnings=warnings,
            )

        return data, warnings

    @staticmethod
    def _is_valid_url(url: str) -> bool:
        if not url or len(url) < 10:
            return False
        if url.startswith("data:") or url.startswith("javascript:"):
            return False
        try:
            parsed = urlparse(url)
            return parsed.scheme in ("http", "https") and bool(parsed.netloc)
        except Exception:
            return False
