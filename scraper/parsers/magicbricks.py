"""
MagicBricks property detail page parser.

Extracts structured property data from MagicBricks detail pages.
Uses site-specific CSS selectors + embedded JavaScript JSON objects
as primary sources, with fallback to the generic parser.

Brittle notes (documented for future maintenance):
- MagicBricks embeds property data in window.__MAGICBRICKS_DATA__ or
  window.__INITIAL_DATA__ inside <script> tags. These are the most reliable
  source and take priority over HTML selectors.
- The CSS class names (e.g., .mb-srp-card, .pdTitle) change with
  site redesigns. If extraction fails, check these first.
- Gallery images are often lazy-loaded; Playwright networkidle wait should
  expose them in data-src attributes.
- Phone numbers are typically revealed only after a JavaScript interaction
  ("View Phone Number" button). They will NOT be captured without additional
  interaction logic.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Optional

from scrapy.http import Response

from scraper.models.enums import PropertyType, DealerType
from scraper.models.property_item import PropertyItem
from scraper.normalizer.text import clean_text, clean_list, first_non_empty
from scraper.normalizer.price import normalize_price
from scraper.normalizer.area import normalize_area
from scraper.normalizer.url import make_absolute, extract_domain
from scraper.parsers.generic import GenericParser
from scraper.parsers.image_extractor import ImageExtractor
from scraper.utils.patterns import BHK_PATTERN, BATH_PATTERN, BALCONY_PATTERN
from scraper.utils.logging import get_logger

logger = get_logger(__name__)

# JS data blob patterns to try
_JS_DATA_PATTERNS = [
    re.compile(r"window\.__MAGICBRICKS_DATA__\s*=\s*(\{.+?\});", re.DOTALL),
    re.compile(r"window\.__INITIAL_DATA__\s*=\s*(\{.+?\});", re.DOTALL),
    re.compile(r"window\.__DATA__\s*=\s*(\{.+?\});", re.DOTALL),
    re.compile(r"var\s+propertyData\s*=\s*(\{.+?\});", re.DOTALL),
]


def _try_parse_json(text: str) -> Optional[dict]:
    try:
        return json.loads(text)
    except Exception:
        return None


class MagicBricksParser:
    name = "magicbricks"
    domain_patterns = ["magicbricks.com"]

    def can_handle(self, url: str) -> bool:
        return "magicbricks.com" in url

    def extract(
        self,
        response: Response,
        query: str,
        xhr_payloads: list[dict],
    ) -> PropertyItem:
        url = response.url
        base_url = url

        # Start with generic extraction as the base
        generic = GenericParser()
        item = generic.extract(response, query, xhr_payloads)
        item["source_site"] = "magicbricks.com"

        # Attempt to extract from embedded JS data blobs first (most reliable)
        js_data = self._extract_js_data(response)
        if js_data:
            self._enrich_from_js_data(item, js_data, base_url)

        # Also try XHR payloads (sometimes MB loads property data via API)
        for payload in xhr_payloads:
            self._enrich_from_xhr(item, payload, base_url)

        # HTML selector extraction (fills gaps left by JS/XHR extraction)
        self._extract_from_html(item, response, base_url)

        # Re-run image extraction with MB-specific selectors on top of generic
        extractor = ImageExtractor(base_url)
        extra_images = self._extract_mb_images(response, base_url)
        generic_images = extractor.extract_all(response, xhr_payloads)
        # Merge: MB-specific first, then generic (dedup handled downstream)
        seen = set()
        merged = []
        for img in extra_images + generic_images:
            k = img.lower()
            if k not in seen:
                seen.add(k)
                merged.append(img)
        item["images"] = merged

        logger.info(
            "parser.magicbricks.extracted",
            url=url,
            images=len(item.get("images", [])),
            from_js=bool(js_data),
            from_xhr=bool(xhr_payloads),
        )
        return item

    # ------------------------------------------------------------------
    # Embedded JS data extraction
    # ------------------------------------------------------------------

    def _extract_js_data(self, response: Response) -> Optional[dict]:
        all_scripts = "\n".join(response.css("script:not([src])::text").getall())
        for pattern in _JS_DATA_PATTERNS:
            m = pattern.search(all_scripts)
            if m:
                data = _try_parse_json(m.group(1))
                if data:
                    return data
        return None

    def _enrich_from_js_data(self, item: PropertyItem, data: dict, base_url: str) -> None:
        """Walk common MB JS data structures to extract fields."""
        # MB often nests under 'propertyData', 'listing', or 'property'
        prop = (
            data.get("propertyData")
            or data.get("listing")
            or data.get("property")
            or data
        )

        if not isinstance(prop, dict):
            return

        # Title
        if not item.get("title"):
            item["title"] = clean_text(
                prop.get("name") or prop.get("title") or prop.get("propertyTitle")
            )

        # Price
        if not item.get("price_raw"):
            price_raw = (
                prop.get("price_display")
                or prop.get("priceDisplay")
                or prop.get("price")
            )
            if price_raw:
                item["price_raw"] = str(price_raw)
                item["price_value"] = normalize_price(str(price_raw))

        # Area
        if not item.get("area_raw"):
            area_raw = (
                prop.get("area_display")
                or prop.get("areaDisplay")
                or prop.get("carpet_area")
                or prop.get("carpet")
            )
            if area_raw:
                item["area_raw"] = str(area_raw)
                val, unit = normalize_area(str(area_raw))
                item["area_value"] = val
                item["area_unit"] = unit

        # Bedrooms
        if not item.get("bedrooms"):
            beds = prop.get("bedrooms") or prop.get("bedroom") or prop.get("bhk")
            if beds is not None:
                try:
                    item["bedrooms"] = int(beds)
                except (ValueError, TypeError):
                    pass

        # City / Locality
        if not item.get("city"):
            item["city"] = clean_text(prop.get("city") or prop.get("cityName"))
        if not item.get("locality"):
            item["locality"] = clean_text(
                prop.get("locality") or prop.get("localityName") or prop.get("sector")
            )

        # Address
        if not item.get("address"):
            item["address"] = clean_text(
                prop.get("address") or prop.get("fullAddress")
            )

        # Property type
        if not item.get("property_type"):
            pt = prop.get("propertyType") or prop.get("property_type") or ""
            if pt:
                item["property_type"] = PropertyType.from_text(str(pt)).value

        # Dealer / builder
        dealer = prop.get("postedBy") or prop.get("dealer") or prop.get("seller") or {}
        if isinstance(dealer, dict):
            if not item.get("dealer_name"):
                item["dealer_name"] = clean_text(
                    dealer.get("name") or dealer.get("dealerName")
                )
            if not item.get("dealer_type"):
                dt = dealer.get("type") or dealer.get("dealerType") or ""
                item["dealer_type"] = DealerType.from_text(str(dt)).value

        # Amenities
        amenities = prop.get("amenities") or prop.get("features") or []
        if isinstance(amenities, list):
            item["amenities"] = clean_list([str(a) for a in amenities])

        # Description
        if not item.get("description"):
            item["description"] = clean_text(
                prop.get("description") or prop.get("overview")
            )

        # Property ID
        if not item.get("property_id"):
            item["property_id"] = str(
                prop.get("propertyId") or prop.get("listing_id") or ""
            ) or None

    # ------------------------------------------------------------------
    # XHR payload enrichment
    # ------------------------------------------------------------------

    def _enrich_from_xhr(self, item: PropertyItem, payload: dict, base_url: str) -> None:
        """Best-effort extraction from an XHR API response payload."""
        # Try the same structure as JS data
        self._enrich_from_js_data(item, payload, base_url)
        # Extract any images nested in payload
        extractor = ImageExtractor(base_url)
        xhr_images = extractor._from_xhr_payloads([payload])
        if xhr_images:
            existing = set(img.lower() for img in item.get("images", []))
            new_images = [img for img in xhr_images if img.lower() not in existing]
            item["images"] = item.get("images", []) + new_images

    # ------------------------------------------------------------------
    # HTML selector extraction
    # ------------------------------------------------------------------

    def _extract_from_html(self, item: PropertyItem, response: Response, base_url: str) -> None:
        """
        MB-specific CSS selectors. These are brittle and should be
        checked when the site updates its frontend.
        """
        # Title selectors
        if not item.get("title"):
            item["title"] = first_non_empty(
                response.css("h1.pdTitle::text").get(),
                response.css("h1.PropertyInfo__address::text").get(),
                response.css(".property-desc__head h1::text").get(),
                response.css("h1::text").get(),
            )

        # Price selectors
        if not item.get("price_raw"):
            price_raw = first_non_empty(
                response.css(".mb-price::text, .price-tag::text, #priceInfo::text").get(),
                response.css("[class*='price']::text").get(),
            )
            if price_raw:
                item["price_raw"] = clean_text(price_raw)
                item["price_value"] = normalize_price(price_raw)

        # Area
        if not item.get("area_raw"):
            area_raw = first_non_empty(
                response.css(".mb-size::text, [class*='area']::text, [class*='size']::text").get()
            )
            if area_raw:
                item["area_raw"] = clean_text(area_raw)
                val, unit = normalize_area(area_raw)
                item["area_value"] = val
                item["area_unit"] = unit

        # BHK from breadcrumb / configuration section
        visible_text = " ".join(response.css(".mb-srp-card div::text, .unit-detail::text, "
                                             ".property-desc__body::text").getall())
        if visible_text:
            if not item.get("bedrooms"):
                m = BHK_PATTERN.search(visible_text)
                if m:
                    try:
                        item["bedrooms"] = int(m.group(1))
                    except ValueError:
                        pass
            if not item.get("bathrooms"):
                m = BATH_PATTERN.search(visible_text)
                if m:
                    try:
                        item["bathrooms"] = int(m.group(1))
                    except ValueError:
                        pass

        # Locality
        if not item.get("locality"):
            item["locality"] = first_non_empty(
                response.css(".pdLoc::text, .locality::text, [class*='locality']::text").get(),
                response.css("[class*='location']::text").get(),
            )

        # City
        if not item.get("city"):
            item["city"] = first_non_empty(
                response.css(".city::text, [class*='city']::text").get()
            )

        # Dealer
        if not item.get("dealer_name"):
            item["dealer_name"] = first_non_empty(
                response.css(".seller-name::text, .agent-name::text, "
                             "[class*='dealer']::text, [class*='seller']::text").get()
            )

        # Amenities
        if not item.get("amenities"):
            amenities = response.css(
                ".amenities li::text, .amenity-list li::text, "
                "[class*='amenity'] .name::text"
            ).getall()
            item["amenities"] = clean_list(amenities)

        # Description
        if not item.get("description"):
            paragraphs = response.css(
                ".prop-desc::text, .description p::text, "
                "[class*='overview'] p::text"
            ).getall()
            if paragraphs:
                item["description"] = clean_text(" ".join(paragraphs))

    # ------------------------------------------------------------------
    # MB-specific image extraction
    # ------------------------------------------------------------------

    def _extract_mb_images(self, response: Response, base_url: str) -> list[str]:
        """
        MagicBricks-specific image selectors for the photo gallery.
        Brittle note: MB uses React-rendered carousels; images are best
        captured via networkidle wait + data-src scanning.
        """
        urls: list[str] = []

        # Gallery carousel images
        for sel in [
            "img.gallery-img",
            ".photos-list img",
            ".carousel img",
            "[class*='gallery'] img",
            "[class*='photo'] img",
            "[class*='image'] img",
        ]:
            for img in response.css(sel):
                for attr in ["src", "data-src", "data-lazy-src", "data-original"]:
                    val = img.attrib.get(attr, "")
                    if val and val.startswith("http"):
                        urls.append(val)
                        break

        # Floor plans (often separate from gallery)
        for sel in ["[class*='floorplan'] img", "[class*='floor-plan'] img"]:
            for img in response.css(sel):
                val = img.attrib.get("src") or img.attrib.get("data-src", "")
                if val:
                    full = make_absolute(val, base_url)
                    response.meta.get  # no-op to satisfy linter
                    item_floor_plans = getattr(response, "_floor_plan_urls", [])

        return [make_absolute(u, base_url) for u in urls if u]
