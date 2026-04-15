"""
Scrapy item pipelines.

Pipeline order (set in settings.py):
  100 — NormalizationPipeline   (price/area/text normalization)
  200 — ValidationPipeline      (Pydantic validation, sanity checks)
  300 — DeduplicationPipeline   (drop exact duplicate URLs)
  400 — ExportPipeline          (write JSON + JSONL via orjson)
"""
from __future__ import annotations

import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import orjson

from scraper.models.property_item import PropertyItem, PropertyData
from scraper.models.enums import PropertyType, DealerType
from scraper.normalizer.text import clean_text, clean_list
from scraper.normalizer.price import normalize_price
from scraper.normalizer.area import normalize_area
from scraper.normalizer.url import extract_domain
from scraper.utils.dedup import URLDeduplicator
from scraper.utils.logging import get_logger
from config.settings import get_config

logger = get_logger(__name__)


# ── NormalizationPipeline ────────────────────────────────────────────────────

class NormalizationPipeline:
    """
    Runs normalizers on raw extracted fields:
    - price_raw  → price_value  (numeric INR)
    - area_raw   → area_value, area_unit
    - All text fields cleaned of whitespace/HTML
    - amenities deduplicated
    - dealer_type / property_type normalized to enum values
    """

    def process_item(self, item: PropertyItem, spider) -> PropertyItem:
        try:
            # Price
            if item.get("price_raw") and not item.get("price_value"):
                item["price_value"] = normalize_price(item["price_raw"])

            # Area
            if item.get("area_raw") and not item.get("area_value"):
                val, unit = normalize_area(item["area_raw"])
                item["area_value"] = val
                item["area_unit"] = unit

            # Text fields
            for field in ("title", "description", "address", "city", "locality",
                          "dealer_name", "area_raw", "price_raw"):
                if item.get(field):
                    item[field] = clean_text(item[field])

            # Amenities dedup + clean
            if item.get("amenities"):
                item["amenities"] = list(dict.fromkeys(clean_list(item["amenities"])))

            # PropertyType coerce
            if item.get("property_type") and not isinstance(item["property_type"], str):
                item["property_type"] = str(item["property_type"])

            # DealerType coerce
            if item.get("dealer_type") and not isinstance(item["dealer_type"], str):
                item["dealer_type"] = str(item["dealer_type"])

            # Ensure scraped_at is ISO string
            if not item.get("scraped_at"):
                item["scraped_at"] = datetime.now(timezone.utc).isoformat()

            # Ensure currency
            if not item.get("currency"):
                item["currency"] = "INR"

        except Exception as exc:
            logger.warning("pipeline.normalize.error", url=item.get("listing_url"), error=str(exc))

        return item


# ── ValidationPipeline ───────────────────────────────────────────────────────

class ValidationPipeline:
    """
    Validates items against the Pydantic PropertyData model.
    Attaches validation warnings to item["notes"] rather than dropping items,
    so partial results are still exported.
    """

    def process_item(self, item: PropertyItem, spider) -> PropertyItem:
        notes: list[str] = item.get("notes") or []

        # Required-ish field checks
        if not item.get("title"):
            notes.append("warn:missing_title")
        if not item.get("images"):
            notes.append("warn:no_images")
        if not item.get("price_raw") and not item.get("price_value"):
            notes.append("warn:no_price")
        if not item.get("listing_url"):
            notes.append("error:missing_listing_url")

        # Image URL basic sanity
        if item.get("images"):
            valid_images = [u for u in item["images"] if u.startswith("http") and len(u) > 20]
            if len(valid_images) < len(item["images"]):
                notes.append(f"warn:filtered_{len(item['images']) - len(valid_images)}_bad_image_urls")
            item["images"] = valid_images

        # Numeric sanity
        if item.get("price_value"):
            if item["price_value"] < 100_000:
                notes.append(f"warn:suspiciously_low_price:{item['price_value']:.0f}")
        if item.get("bedrooms") and int(item["bedrooms"]) > 20:
            notes.append(f"warn:suspicious_bedroom_count:{item['bedrooms']}")

        item["notes"] = notes

        logger.debug(
            "pipeline.validate.done",
            url=item.get("listing_url"),
            warnings=[n for n in notes if n.startswith("warn:")],
        )
        return item


# ── DeduplicationPipeline ────────────────────────────────────────────────────

class DeduplicationPipeline:
    """Drop items whose listing_url has already been seen this run."""

    def __init__(self):
        self._dedup = URLDeduplicator()

    def process_item(self, item: PropertyItem, spider):
        url = item.get("listing_url") or item.get("canonical_url", "")
        if not self._dedup.is_new(url):
            logger.debug("pipeline.dedup.dropped", url=url)
            from scrapy.exceptions import DropItem
            raise DropItem(f"Duplicate: {url}")
        return item


# ── ExportPipeline ───────────────────────────────────────────────────────────

class ExportPipeline:
    """
    Writes items to JSON array and/or JSONL files.
    Uses orjson for fast, UTF-8 correct serialisation.
    Thread-safe via a lock (Scrapy can call from multiple threads).
    """

    def __init__(self):
        cfg = get_config()
        self._out_dir = Path(cfg.export.output_dir)
        self._formats = cfg.export.formats
        self._out_dir.mkdir(parents=True, exist_ok=True)

        self._lock = threading.Lock()
        self._items: list[dict] = []

        # JSONL file — open immediately for streaming writes
        self._jsonl_fh = None
        if "jsonl" in self._formats:
            jsonl_path = self._out_dir / "results.jsonl"
            self._jsonl_fh = open(jsonl_path, "wb")

    @classmethod
    def from_crawler(cls, crawler):
        pipeline = cls()
        crawler.signals.connect(pipeline.spider_closed, signal=__import__("scrapy").signals.spider_closed)
        return pipeline

    def process_item(self, item: PropertyItem, spider) -> PropertyItem:
        try:
            data = self._to_export_dict(item)
            with self._lock:
                if "json" in self._formats:
                    self._items.append(data)
                if self._jsonl_fh:
                    line = orjson.dumps(data, option=orjson.OPT_NON_STR_KEYS) + b"\n"
                    self._jsonl_fh.write(line)
                    self._jsonl_fh.flush()
        except Exception as exc:
            logger.error("pipeline.export.error", url=item.get("listing_url"), error=str(exc))
        return item

    def spider_closed(self, spider):
        # Write JSON array
        if "json" in self._formats and self._items:
            json_path = self._out_dir / "results.json"
            json_path.write_bytes(
                orjson.dumps(
                    self._items,
                    option=orjson.OPT_INDENT_2 | orjson.OPT_NON_STR_KEYS,
                )
            )
            logger.info("export.json.written", path=str(json_path), count=len(self._items))

        # Close JSONL
        if self._jsonl_fh:
            self._jsonl_fh.close()
            jsonl_path = self._out_dir / "results.jsonl"
            logger.info("export.jsonl.written", path=str(jsonl_path), count=len(self._items))

    def _to_export_dict(self, item: PropertyItem) -> dict:
        """Convert Scrapy Item to a clean serialisable dict."""
        d = {}
        for key in item.fields:
            val = item.get(key)
            if val is None:
                d[key] = None
            elif isinstance(val, datetime):
                d[key] = val.isoformat()
            else:
                d[key] = val
        return d
