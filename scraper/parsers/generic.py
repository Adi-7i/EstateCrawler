"""
Generic property page parser.

Always runs as a fallback. Extracts data from universal HTML patterns:
- <title>, <meta name="description">, <link rel="canonical">
- JSON-LD blocks (schema.org Product / RealEstateListing)
- OpenGraph meta tags
- Regex patterns on visible text (price, area, BHK, bathrooms)
- Image URLs via ImageExtractor
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from typing import Optional

from scrapy.http import Response

from scraper.models.enums import PropertyType, DealerType
from scraper.models.property_item import PropertyItem
from scraper.normalizer.text import clean_text, first_non_empty
from scraper.normalizer.price import normalize_price, extract_price_raw
from scraper.normalizer.area import normalize_area
from scraper.normalizer.url import extract_domain
from scraper.parsers.image_extractor import ImageExtractor
from scraper.utils.patterns import BHK_PATTERN, BATH_PATTERN, BALCONY_PATTERN, PHONE_PATTERN
from scraper.utils.logging import get_logger

logger = get_logger(__name__)


class GenericParser:
    name = "generic"
    domain_patterns: list[str] = []  # handles any domain as fallback

    def can_handle(self, url: str) -> bool:
        return True  # always available as fallback

    def extract(
        self,
        response: Response,
        query: str,
        xhr_payloads: list[dict],
    ) -> PropertyItem:
        url = response.url
        base_url = url
        item = PropertyItem()

        item["query"] = query
        item["listing_url"] = url
        item["source_site"] = extract_domain(url)
        item["scraped_at"] = datetime.now(timezone.utc).isoformat()
        item["notes"] = []
        item["raw_api_payloads"] = xhr_payloads or []
        item["images"] = []
        item["floor_plan_urls"] = []
        item["brochure_urls"] = []
        item["amenities"] = []
        item["phone_numbers"] = []

        # --- Title ---
        title = first_non_empty(
            response.css("h1::text").get(),
            response.css("title::text").get(),
            response.css('meta[property="og:title"]::attr(content)').get(),
        )
        item["title"] = clean_text(title)

        # --- Canonical URL ---
        canonical = response.css('link[rel="canonical"]::attr(href)').get()
        item["canonical_url"] = canonical or url

        # --- Meta description ---
        desc = first_non_empty(
            response.css('meta[name="description"]::attr(content)').get(),
            response.css('meta[property="og:description"]::attr(content)').get(),
        )
        item["description"] = clean_text(desc)

        # --- JSON-LD ---
        jsonld = self._extract_jsonld(response)
        item["jsonld"] = jsonld
        if jsonld:
            self._enrich_from_jsonld(item, jsonld)

        # --- Extract from visible text ---
        visible_text = " ".join(response.css("body *::text").getall())
        self._extract_from_text(item, visible_text)

        # --- Images ---
        extractor = ImageExtractor(base_url)
        item["images"] = extractor.extract_all(response, xhr_payloads)

        # --- Property type (from title) ---
        if item.get("title") and not item.get("property_type"):
            item["property_type"] = PropertyType.from_text(item["title"]).value

        if not item.get("title"):
            item["notes"].append("missing_title")
        if not item.get("images"):
            item["notes"].append("no_images_found")

        logger.info(
            "parser.generic.extracted",
            url=url,
            fields=self._count_filled(item),
            images=len(item.get("images", [])),
        )
        return item

    # ------------------------------------------------------------------
    # JSON-LD extraction
    # ------------------------------------------------------------------

    def _extract_jsonld(self, response: Response) -> Optional[dict]:
        for script in response.css('script[type="application/ld+json"]::text').getall():
            try:
                data = json.loads(script)
                # Accept either a single object or @graph array
                if isinstance(data, list):
                    data = data[0]
                if isinstance(data, dict):
                    return data
            except Exception:
                continue
        return None

    def _enrich_from_jsonld(self, item: PropertyItem, jld: dict) -> None:
        # Title
        if not item.get("title"):
            item["title"] = clean_text(jld.get("name"))

        # Description
        if not item.get("description"):
            item["description"] = clean_text(jld.get("description"))

        # Price
        if not item.get("price_raw"):
            offers = jld.get("offers", {})
            if isinstance(offers, dict):
                raw = str(offers.get("price", ""))
                if raw:
                    item["price_raw"] = raw
                    item["price_value"] = normalize_price(raw)

        # Address
        addr = jld.get("address", {})
        if isinstance(addr, dict):
            locality = addr.get("addressLocality") or addr.get("addressRegion")
            if locality and not item.get("locality"):
                item["locality"] = clean_text(locality)
            if not item.get("address"):
                item["address"] = clean_text(
                    addr.get("streetAddress", "") + " " + str(locality or "")
                )

    # ------------------------------------------------------------------
    # Regex extraction from visible text
    # ------------------------------------------------------------------

    def _extract_from_text(self, item: PropertyItem, text: str) -> None:
        # Price
        if not item.get("price_raw"):
            price_raw = extract_price_raw(text)
            if price_raw:
                item["price_raw"] = price_raw
                item["price_value"] = normalize_price(price_raw)

        # Area
        if not item.get("area_raw"):
            from scraper.utils.patterns import AREA_PATTERN
            m = AREA_PATTERN.search(text)
            if m:
                raw = m.group(0)
                item["area_raw"] = raw
                val, unit = normalize_area(raw)
                item["area_value"] = val
                item["area_unit"] = unit

        # BHK
        if not item.get("bedrooms"):
            m = BHK_PATTERN.search(text)
            if m:
                try:
                    item["bedrooms"] = int(m.group(1))
                except ValueError:
                    pass

        # Bathrooms
        if not item.get("bathrooms"):
            m = BATH_PATTERN.search(text)
            if m:
                try:
                    item["bathrooms"] = int(m.group(1))
                except ValueError:
                    pass

        # Balconies
        if not item.get("balconies"):
            m = BALCONY_PATTERN.search(text)
            if m:
                try:
                    item["balconies"] = int(m.group(1))
                except ValueError:
                    pass

        # Phone numbers
        phones = PHONE_PATTERN.findall(text)
        if phones:
            item["phone_numbers"] = list(dict.fromkeys(phones))  # dedup preserving order

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _count_filled(self, item: PropertyItem) -> int:
        return sum(1 for v in item.values() if v is not None and v != [] and v != {})
