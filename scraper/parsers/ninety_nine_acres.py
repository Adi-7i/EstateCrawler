"""
99acres property detail page parser.

Extracts structured property data from 99acres detail pages.
99acres is a Next.js app; the primary extraction source is
window.__NEXT_DATA__ embedded in a <script id="__NEXT_DATA__"> tag.

Brittle notes (documented for future maintenance):
- window.__NEXT_DATA__.props.pageProps.propertyData is the most
  reliable source. The exact key path may shift between site versions.
- CSS selectors on 99acres are frequently changed with React re-renders.
  Treat them as secondary fallbacks only.
- Gallery images on 99acres are often served from 'img.staticmb.com'
  or 'imgcdn.99acres.com' with query-param-based sizing.
  Stripping ?width=XXX gives a larger version.
- Phone numbers require a JS-triggered API call and won't appear in
  static HTML. This is documented but not bypassed in Phase 1.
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

# Additional JS data patterns beyond __NEXT_DATA__
_JS_PATTERNS = [
    re.compile(r"window\.__99ACRES_DATA__\s*=\s*(\{.+?\});", re.DOTALL),
    re.compile(r"window\.__PROPERTY_DATA__\s*=\s*(\{.+?\});", re.DOTALL),
    re.compile(r"var\s+propData\s*=\s*(\{.+?\});", re.DOTALL),
]


def _try_parse_json(text: str) -> Optional[dict]:
    try:
        return json.loads(text)
    except Exception:
        return None


class NinetyNineAcresParser:
    name = "99acres"
    domain_patterns = ["99acres.com"]

    def can_handle(self, url: str) -> bool:
        return "99acres.com" in url

    def extract(
        self,
        response: Response,
        query: str,
        xhr_payloads: list[dict],
    ) -> PropertyItem:
        url = response.url
        base_url = url

        # Start with generic extraction
        generic = GenericParser()
        item = generic.extract(response, query, xhr_payloads)
        item["source_site"] = "99acres.com"

        # Try __NEXT_DATA__ first (most reliable for Next.js apps)
        next_data = self._extract_next_data(response)
        if next_data:
            self._enrich_from_next_data(item, next_data, base_url)
            item["notes"].append("source:__NEXT_DATA__") if "source:__NEXT_DATA__" not in item.get("notes", []) else None
        else:
            item["notes"].append("warn:no_next_data_found")

        # Fallback: other embedded JS blobs
        if not next_data:
            js_data = self._extract_js_data(response)
            if js_data:
                self._enrich_from_js_data(item, js_data, base_url)

        # XHR payloads (99acres loads detail panels via API)
        for payload in xhr_payloads:
            self._enrich_from_xhr(item, payload, base_url)

        # HTML selector fallback
        self._extract_from_html(item, response, base_url)

        # Image extraction: 99acres-specific selectors + generic
        extractor = ImageExtractor(base_url)
        extra_images = self._extract_99acres_images(response, base_url)
        generic_images = extractor.extract_all(response, xhr_payloads)
        seen = set()
        merged = []
        for img in extra_images + generic_images:
            k = img.lower()
            if k not in seen:
                seen.add(k)
                merged.append(img)
        item["images"] = merged

        logger.info(
            "parser.99acres.extracted",
            url=url,
            images=len(item.get("images", [])),
            from_next_data=bool(next_data),
            from_xhr=bool(xhr_payloads),
        )
        return item

    # ------------------------------------------------------------------
    # __NEXT_DATA__ extraction (primary)
    # ------------------------------------------------------------------

    def _extract_next_data(self, response: Response) -> Optional[dict]:
        raw = response.css("script#__NEXT_DATA__::text").get()
        if not raw:
            return None
        return _try_parse_json(raw)

    def _enrich_from_next_data(self, item: PropertyItem, data: dict, base_url: str) -> None:
        """Navigate __NEXT_DATA__ → props → pageProps → propertyData."""
        props = data.get("props", {})
        page_props = props.get("pageProps", {})

        # 99acres uses various top-level keys; try each
        prop = (
            page_props.get("propertyData")
            or page_props.get("property")
            or page_props.get("listing")
            or page_props.get("propDetail")
            or {}
        )

        if not prop:
            # Fallback: search the whole pageProps for likely property objects
            for key, val in page_props.items():
                if isinstance(val, dict) and ("price" in val or "bedrooms" in val):
                    prop = val
                    break

        self._enrich_from_prop_dict(item, prop, base_url)

    def _enrich_from_prop_dict(self, item: PropertyItem, prop: dict, base_url: str) -> None:
        if not isinstance(prop, dict):
            return

        # Title
        if not item.get("title"):
            item["title"] = clean_text(
                prop.get("name") or prop.get("title") or prop.get("property_title")
            )

        # Price
        if not item.get("price_raw"):
            price_raw = (
                prop.get("price_display")
                or prop.get("price")
                or prop.get("expected_price")
                or prop.get("priceDisplay")
            )
            if price_raw:
                item["price_raw"] = str(price_raw)
                item["price_value"] = normalize_price(str(price_raw))

        # Area
        if not item.get("area_raw"):
            area_raw = (
                prop.get("carpet_area")
                or prop.get("builtup_area")
                or prop.get("area")
                or prop.get("superarea")
            )
            if area_raw:
                item["area_raw"] = str(area_raw)
                val, unit = normalize_area(str(area_raw))
                item["area_value"] = val
                item["area_unit"] = unit

        # Bedrooms
        if not item.get("bedrooms"):
            beds = (
                prop.get("bedrooms")
                or prop.get("bedroom_num")
                or prop.get("bhk_type")
            )
            if beds is not None:
                try:
                    item["bedrooms"] = int(str(beds).split()[0])
                except (ValueError, TypeError, IndexError):
                    pass

        # Bathrooms
        if not item.get("bathrooms"):
            baths = prop.get("bathroom_num") or prop.get("bathrooms")
            if baths is not None:
                try:
                    item["bathrooms"] = int(baths)
                except (ValueError, TypeError):
                    pass

        # Balconies
        if not item.get("balconies"):
            bal = prop.get("balcony_num") or prop.get("balconies")
            if bal is not None:
                try:
                    item["balconies"] = int(bal)
                except (ValueError, TypeError):
                    pass

        # Location
        if not item.get("city"):
            item["city"] = clean_text(
                prop.get("city") or prop.get("city_name")
            )
        if not item.get("locality"):
            item["locality"] = clean_text(
                prop.get("locality") or prop.get("locality_name") or prop.get("sector")
            )
        if not item.get("address"):
            item["address"] = clean_text(
                prop.get("address") or prop.get("full_address")
            )

        # Property type
        if not item.get("property_type"):
            pt = prop.get("property_type") or prop.get("sub_type") or ""
            item["property_type"] = PropertyType.from_text(str(pt)).value

        # Property ID
        if not item.get("property_id"):
            pid = prop.get("id") or prop.get("property_id") or prop.get("listing_id")
            item["property_id"] = str(pid) if pid else None

        # Dealer
        dealer = (
            prop.get("posted_by")
            or prop.get("dealer")
            or prop.get("builder")
            or {}
        )
        if isinstance(dealer, dict):
            if not item.get("dealer_name"):
                item["dealer_name"] = clean_text(
                    dealer.get("name") or dealer.get("comp_name")
                )
            if not item.get("dealer_type"):
                dt = dealer.get("type") or dealer.get("user_type") or ""
                item["dealer_type"] = DealerType.from_text(str(dt)).value

        # Amenities
        amenities_raw = (
            prop.get("amenities")
            or prop.get("features")
            or prop.get("facilities")
            or []
        )
        if isinstance(amenities_raw, list):
            item["amenities"] = item.get("amenities", []) + clean_list(
                [str(a.get("name", a)) if isinstance(a, dict) else str(a)
                 for a in amenities_raw]
            )

        # Description
        if not item.get("description"):
            item["description"] = clean_text(
                prop.get("description")
                or prop.get("about")
                or prop.get("remarks")
            )

        # Images from prop dict
        images_raw = (
            prop.get("gallery")
            or prop.get("images")
            or prop.get("photos")
            or []
        )
        if isinstance(images_raw, list):
            extra_images = []
            for img in images_raw:
                if isinstance(img, str) and img.startswith("http"):
                    extra_images.append(img)
                elif isinstance(img, dict):
                    url_val = img.get("url") or img.get("src") or img.get("path", "")
                    if url_val:
                        extra_images.append(make_absolute(url_val, base_url))
            if extra_images:
                existing = set(i.lower() for i in item.get("images", []))
                item["images"] = item.get("images", []) + [
                    img for img in extra_images if img.lower() not in existing
                ]

        # Floor plans
        floor_plans = prop.get("floor_plan") or prop.get("floorPlan") or []
        if isinstance(floor_plans, list):
            fps = [
                make_absolute(fp if isinstance(fp, str) else fp.get("url", ""), base_url)
                for fp in floor_plans
                if fp
            ]
            item["floor_plan_urls"] = item.get("floor_plan_urls", []) + [f for f in fps if f]

    # ------------------------------------------------------------------
    # Other JS blob fallback
    # ------------------------------------------------------------------

    def _extract_js_data(self, response: Response) -> Optional[dict]:
        all_scripts = "\n".join(response.css("script:not([src])::text").getall())
        for pattern in _JS_PATTERNS:
            m = pattern.search(all_scripts)
            if m:
                data = _try_parse_json(m.group(1))
                if data:
                    return data
        return None

    def _enrich_from_js_data(self, item: PropertyItem, data: dict, base_url: str) -> None:
        prop = data.get("propertyData") or data.get("property") or data
        self._enrich_from_prop_dict(item, prop, base_url)

    # ------------------------------------------------------------------
    # XHR payload enrichment
    # ------------------------------------------------------------------

    def _enrich_from_xhr(self, item: PropertyItem, payload: dict, base_url: str) -> None:
        self._enrich_from_prop_dict(item, payload, base_url)
        extractor = ImageExtractor(base_url)
        xhr_images = extractor._from_xhr_payloads([payload])
        if xhr_images:
            existing = set(img.lower() for img in item.get("images", []))
            item["images"] = item.get("images", []) + [
                img for img in xhr_images if img.lower() not in existing
            ]

    # ------------------------------------------------------------------
    # HTML selector fallback
    # ------------------------------------------------------------------

    def _extract_from_html(self, item: PropertyItem, response: Response, base_url: str) -> None:
        """
        99acres CSS selectors. Subject to change with React component updates.
        Treat as last-resort fallback only.
        """
        if not item.get("title"):
            item["title"] = first_non_empty(
                response.css('h1[itemprop="name"]::text').get(),
                response.css(".projContDtl h1::text").get(),
                response.css(".property-heading h1::text").get(),
                response.css("h1::text").get(),
            )

        if not item.get("price_raw"):
            price_raw = first_non_empty(
                response.css('[itemprop="price"]::attr(content)').get(),
                response.css(".priceVal::text").get(),
                response.css("[class*='price']::text").get(),
            )
            if price_raw:
                item["price_raw"] = clean_text(price_raw)
                item["price_value"] = normalize_price(price_raw)

        if not item.get("area_raw"):
            area_raw = first_non_empty(
                response.css('[itemprop="floorSize"]::attr(content)').get(),
                response.css(".areaVal::text").get(),
                response.css("[class*='area']::text").get(),
            )
            if area_raw:
                item["area_raw"] = clean_text(area_raw)
                val, unit = normalize_area(area_raw)
                item["area_value"] = val
                item["area_unit"] = unit

        if not item.get("locality"):
            item["locality"] = first_non_empty(
                response.css('[itemprop="addressLocality"]::text').get(),
                response.css(".localityName::text, .locality::text").get(),
            )

        if not item.get("city"):
            item["city"] = first_non_empty(
                response.css('[itemprop="addressRegion"]::text').get(),
                response.css(".cityName::text, .city::text").get(),
            )

        if not item.get("dealer_name"):
            item["dealer_name"] = first_non_empty(
                response.css(".agentName::text, .agentDetail .name::text, "
                             "[class*='agent'] .name::text").get()
            )

        if not item.get("amenities"):
            amenities = response.css(
                ".amenitiesList li::text, .amenitiesTab .name::text, "
                "[class*='amenity']::text"
            ).getall()
            item["amenities"] = clean_list(amenities)

        if not item.get("description"):
            desc_parts = response.css(
                ".descCont p::text, .propertyDesc p::text, "
                "[class*='description'] p::text"
            ).getall()
            if desc_parts:
                item["description"] = clean_text(" ".join(desc_parts))

    # ------------------------------------------------------------------
    # 99acres-specific image extraction
    # ------------------------------------------------------------------

    def _extract_99acres_images(self, response: Response, base_url: str) -> list[str]:
        """
        99acres-specific gallery image selectors.
        Brittle note: the CDN URL pattern is imgcdn.99acres.com or similar;
        strip query param ?dim=WIDTHxHEIGHT to get full-size images.
        """
        urls: list[str] = []

        selectors = [
            ".gallerySlider img",
            ".sliderImg img",
            "[class*='gallery'] img",
            "[class*='photo'] img",
            "[class*='slider'] img",
        ]
        for sel in selectors:
            for img in response.css(sel):
                for attr in ["src", "data-src", "data-lazy-src", "data-original"]:
                    val = img.attrib.get(attr, "")
                    if val and val.startswith("http"):
                        # Strip dimension parameters → prefer larger image
                        val = re.sub(r"[?&](dim|width|height|size|w|h)=[^&]+", "", val)
                        urls.append(val)
                        break

        return [make_absolute(u, base_url) for u in urls if u]
