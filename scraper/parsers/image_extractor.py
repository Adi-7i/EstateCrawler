"""
Dedicated image URL extraction module.

Pulls image URLs from every plausible source:
  1. <img src> and common lazy-load attributes
  2. srcset attributes
  3. og:image and twitter:image meta tags
  4. JSON-LD @graph image arrays
  5. Embedded JavaScript JSON blobs (window.__INITIAL_STATE__, etc.)
  6. XHR/fetch API payloads captured by Playwright
  7. CSS background-image inline styles
"""
from __future__ import annotations

import json
import re
from typing import Iterator
from urllib.parse import urlparse

from scrapy.http import Response

from scraper.normalizer.url import make_absolute, clean_url
from scraper.utils.logging import get_logger
from scraper.utils.patterns import IMAGE_NOISE_PATTERNS, IMAGE_THUMBNAIL_PATTERNS

logger = get_logger(__name__)

# Lazy-load attribute names to probe on <img> and other tags
_LAZY_ATTRS = [
    "src", "data-src", "data-lazy-src", "data-original",
    "data-lazy", "data-image", "data-url", "data-img-src",
    "data-echo", "data-photo", "data-full-src",
]

# Regex to extract URLs from JS blobs / JSON strings embedded in <script> tags
_URL_IN_STRING_RE = re.compile(
    r"""(?:"|')?(https?://[^"'\s<>]+\.(?:jpg|jpeg|png|webp|gif)(?:\?[^"'\s<>]*)?)(?:"|')?""",
    re.IGNORECASE,
)

# CSS background-image extraction
_CSS_BG_RE = re.compile(
    r"background(?:-image)?\s*:\s*url\(['\"]?(https?://[^)'\"]+)['\"]?\)",
    re.IGNORECASE,
)

# Minimum meaningful image URL length
_MIN_URL_LEN = 25


def _is_noise(url: str) -> bool:
    if len(url) < _MIN_URL_LEN:
        return True
    if IMAGE_NOISE_PATTERNS.search(url):
        return True
    # Data URIs / SVG blobs
    if url.startswith("data:"):
        return True
    return False


def _prefer_full(url: str) -> str:
    """
    Attempt to upgrade a thumbnail URL to a full-size URL by removing
    common thumbnail suffixes/dimensions patterns.

    Brittle note: these patterns are heuristic. Sites change their naming.
    """
    # Remove dimension suffixes like _200x150, -300x200, _thumb
    url = re.sub(r"[_\-]\d{2,4}x\d{2,4}", "", url)
    url = re.sub(r"[_\-](?:thumb|small|sm|xs|tn|t|mini|preview|medium|md)\.", ".", url)
    return url


def _yield_from_srcset(srcset: str, base_url: str) -> Iterator[str]:
    """Parse srcset value: 'url1 1x, url2 2x' → yields each URL."""
    for part in srcset.split(","):
        token = part.strip().split()[0] if part.strip() else ""
        if token:
            yield make_absolute(token, base_url)


class ImageExtractor:
    """
    Multi-source image URL extractor.
    Instantiate once per page; call extract_all().
    """

    def __init__(self, base_url: str) -> None:
        self._base = base_url

    def extract_all(
        self,
        response: Response,
        xhr_payloads: list[dict] | None = None,
    ) -> list[str]:
        """
        Run all extraction strategies and return a deduplicated, cleaned list
        of image URLs in rough quality order (og:image first, then gallery).
        """
        candidates: list[str] = []

        candidates.extend(self._from_og_meta(response))
        candidates.extend(self._from_img_tags(response))
        candidates.extend(self._from_json_ld(response))
        candidates.extend(self._from_embedded_json(response))
        candidates.extend(self._from_css_backgrounds(response))
        if xhr_payloads:
            candidates.extend(self._from_xhr_payloads(xhr_payloads))

        return self._clean(candidates)

    # ------------------------------------------------------------------
    # Source: og:image, twitter:image meta
    # ------------------------------------------------------------------

    def _from_og_meta(self, response: Response) -> list[str]:
        urls = []
        for attr in ("og:image", "twitter:image"):
            vals = response.css(
                f'meta[property="{attr}"]::attr(content), '
                f'meta[name="{attr}"]::attr(content)'
            ).getall()
            urls.extend(vals)
        return [make_absolute(u, self._base) for u in urls if u]

    # ------------------------------------------------------------------
    # Source: <img> tags + lazy-load attributes
    # ------------------------------------------------------------------

    def _from_img_tags(self, response: Response) -> list[str]:
        urls = []
        for tag in response.css("img"):
            for attr in _LAZY_ATTRS:
                val = tag.attrib.get(attr, "")
                if val and val.startswith("http"):
                    urls.append(make_absolute(val, self._base))
                    break  # take first non-empty, avoid double-counting per img

            # srcset
            srcset = tag.attrib.get("srcset", "")
            if srcset:
                urls.extend(_yield_from_srcset(srcset, self._base))

        return urls

    # ------------------------------------------------------------------
    # Source: JSON-LD
    # ------------------------------------------------------------------

    def _from_json_ld(self, response: Response) -> list[str]:
        urls = []
        for script in response.css('script[type="application/ld+json"]::text').getall():
            try:
                data = json.loads(script)
            except Exception:
                continue
            urls.extend(self._walk_json_for_images(data))
        return urls

    def _walk_json_for_images(self, obj, depth: int = 0) -> list[str]:
        if depth > 8:
            return []
        urls = []
        if isinstance(obj, str):
            if obj.startswith("http") and re.search(
                r"\.(jpg|jpeg|png|webp|gif)", obj, re.IGNORECASE
            ):
                urls.append(obj)
        elif isinstance(obj, list):
            for item in obj:
                urls.extend(self._walk_json_for_images(item, depth + 1))
        elif isinstance(obj, dict):
            # Prefer known image keys first
            for key in ("image", "photo", "thumbnail", "url", "contentUrl"):
                if key in obj:
                    urls.extend(self._walk_json_for_images(obj[key], depth + 1))
            for v in obj.values():
                if isinstance(v, (dict, list)):
                    urls.extend(self._walk_json_for_images(v, depth + 1))
        return urls

    # ------------------------------------------------------------------
    # Source: embedded JS JSON blobs in <script> tags
    # ------------------------------------------------------------------

    def _from_embedded_json(self, response: Response) -> list[str]:
        urls = []
        # Scan all inline scripts for image-looking URLs
        scripts = response.css("script:not([src])::text").getall()
        for script in scripts:
            for m in _URL_IN_STRING_RE.finditer(script):
                urls.append(m.group(1))
        return [make_absolute(u, self._base) for u in urls]

    # ------------------------------------------------------------------
    # Source: CSS background-image inline styles
    # ------------------------------------------------------------------

    def _from_css_backgrounds(self, response: Response) -> list[str]:
        urls = []
        for style in response.css("[style]::attr(style)").getall():
            for m in _CSS_BG_RE.finditer(style):
                urls.append(make_absolute(m.group(1), self._base))
        return urls

    # ------------------------------------------------------------------
    # Source: XHR/fetch API payloads captured by Playwright
    # ------------------------------------------------------------------

    def _from_xhr_payloads(self, payloads: list[dict]) -> list[str]:
        urls = []
        for payload in payloads:
            urls.extend(self._walk_json_for_images(payload))
        return urls

    # ------------------------------------------------------------------
    # Cleaning pipeline
    # ------------------------------------------------------------------

    def _clean(self, candidates: list[str]) -> list[str]:
        seen: set[str] = set()
        result: list[str] = []
        for raw_url in candidates:
            if not raw_url:
                continue
            url = clean_url(raw_url)
            if _is_noise(url):
                continue
            upgraded = _prefer_full(url)
            key = upgraded.lower()
            if key in seen:
                continue
            seen.add(key)
            result.append(upgraded)
        return result
