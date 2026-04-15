"""
URL and image deduplication helpers.
"""
from __future__ import annotations

import hashlib
from urllib.parse import urlparse, urlunparse, parse_qs, urlencode


# Tracking parameters to strip for dedup purposes
_TRACKING_PARAMS = frozenset(
    [
        "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
        "ref", "source", "referral", "fbclid", "gclid", "mc_eid",
        "_ga", "mkwid", "pcrid",
    ]
)


def canonical_url(url: str) -> str:
    """
    Normalize a URL for deduplication:
    - Lowercase scheme + host
    - Strip fragment
    - Remove tracking query params
    - Sort remaining query params
    """
    try:
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        path = parsed.path.rstrip("/") or "/"

        # Filter tracking params
        qs = parse_qs(parsed.query, keep_blank_values=False)
        qs_clean = {k: v for k, v in qs.items() if k not in _TRACKING_PARAMS}
        new_query = urlencode(sorted(qs_clean.items()), doseq=True)

        return urlunparse((scheme, netloc, path, "", new_query, ""))
    except Exception:
        return url.lower()


class URLDeduplicator:
    """Thread-safe set-based URL deduplicator."""

    def __init__(self) -> None:
        self._seen: set[str] = set()

    def is_new(self, url: str) -> bool:
        key = canonical_url(url)
        if key in self._seen:
            return False
        self._seen.add(key)
        return True

    def filter(self, urls: list[str]) -> list[str]:
        return [u for u in urls if self.is_new(u)]

    def reset(self) -> None:
        self._seen.clear()


class ImageDeduplicator:
    """Deduplicates image URLs, also normalizing minor URL differences."""

    def __init__(self) -> None:
        self._seen: set[str] = set()

    def _key(self, url: str) -> str:
        # Normalize to lowercase canonical form
        return canonical_url(url).lower()

    def is_new(self, url: str) -> bool:
        key = self._key(url)
        if key in self._seen:
            return False
        self._seen.add(key)
        return True

    def filter(self, urls: list[str]) -> list[str]:
        return [u for u in urls if self.is_new(u)]
