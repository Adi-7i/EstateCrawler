"""
URL normalization: absolutization, deduplication, tracking param stripping.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse, urlunparse, parse_qs, urlencode


_TRACKING = frozenset([
    "utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content",
    "ref", "source", "referral", "fbclid", "gclid", "mc_eid", "_ga",
    "mkwid", "pcrid", "pk_campaign", "pk_kwd",
])


def make_absolute(url: str, base_url: str) -> str:
    """Convert a relative URL to absolute given base URL."""
    if not url:
        return ""
    if url.startswith("//"):
        scheme = urlparse(base_url).scheme or "https"
        return f"{scheme}:{url}"
    if url.startswith("http://") or url.startswith("https://"):
        return url
    return urljoin(base_url, url)


def clean_url(url: str) -> str:
    """Remove fragments and tracking query params, normalize scheme to https."""
    try:
        parsed = urlparse(url)
        # Upgrade http → https for known major sites
        scheme = parsed.scheme
        if scheme == "http":
            scheme = "https"

        qs = parse_qs(parsed.query, keep_blank_values=False)
        qs_clean = {k: v for k, v in qs.items() if k not in _TRACKING}
        new_query = urlencode(sorted(qs_clean.items()), doseq=True)

        return urlunparse((scheme, parsed.netloc, parsed.path, "", new_query, ""))
    except Exception:
        return url


def normalize_image_urls(urls: list[str], base_url: str) -> list[str]:
    """Make all image URLs absolute and clean them."""
    result = []
    for u in urls:
        if not u or u.startswith("data:"):
            continue
        abs_url = make_absolute(u.strip(), base_url)
        if abs_url.startswith("http"):
            result.append(clean_url(abs_url))
    return result


def extract_domain(url: str) -> str:
    """Extract registrable domain (e.g. 'magicbricks.com') from a URL."""
    try:
        import tldextract
        ext = tldextract.extract(url)
        if ext.domain and ext.suffix:
            return f"{ext.domain}.{ext.suffix}"
    except Exception:
        pass
    # Fallback: strip www prefix
    netloc = urlparse(url).netloc
    return re.sub(r"^www\.", "", netloc).lower()
