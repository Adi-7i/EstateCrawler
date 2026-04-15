"""
URL Classifier & Ranker.

Classifies discovered SearXNG result URLs into:
  - DETAIL   — likely a single property detail page (preferred)
  - LISTING  — a search/results/category page
  - NOISE    — blog, article, login, irrelevant

Scores each URL based on pattern matching, title/snippet keywords,
and domain match. Only URLs scoring above the threshold are kept.
"""
from __future__ import annotations

import re
from enum import Enum
from urllib.parse import urlparse

from scraper.models.search_result import SearchResult
from scraper.utils.patterns import (
    PROPERTY_DETAIL_URL_PATTERNS,
    LISTING_PAGE_URL_PATTERNS,
    NOISE_URL_PATTERNS,
    PROPERTY_KEYWORDS,
)
from scraper.utils.logging import get_logger

logger = get_logger(__name__)


class URLCategory(str, Enum):
    DETAIL = "detail"
    LISTING = "listing"
    NOISE = "noise"
    UNKNOWN = "unknown"


def _classify(url: str) -> URLCategory:
    for p in NOISE_URL_PATTERNS:
        if p.search(url):
            return URLCategory.NOISE
    for p in PROPERTY_DETAIL_URL_PATTERNS:
        if p.search(url):
            return URLCategory.DETAIL
    for p in LISTING_PAGE_URL_PATTERNS:
        if p.search(url):
            return URLCategory.LISTING
    return URLCategory.UNKNOWN


def _score(result: SearchResult, user_query: str, allowed_domains: list[str]) -> float:
    url = result.url
    title = result.title or ""
    snippet = result.content or ""
    combined_text = f"{title} {snippet}".lower()
    query_words = set(re.split(r"\W+", user_query.lower())) - {"", "for", "in", "a", "the"}

    score = 0.0
    category = _classify(url)

    # Base score from URL classification
    if category == URLCategory.DETAIL:
        score += 20
    elif category == URLCategory.LISTING:
        score -= 10
    elif category == URLCategory.NOISE:
        score -= 20
    # UNKNOWN starts at 0

    # Domain match bonus
    netloc = urlparse(url).netloc.lower()
    for domain in allowed_domains:
        if domain in netloc:
            score += 8
            break

    # Property keyword hits in title/snippet
    kw_matches = len(PROPERTY_KEYWORDS.findall(combined_text))
    score += min(kw_matches * 2, 10)  # cap at 10

    # Query word overlap in title/snippet
    overlap = sum(1 for w in query_words if w in combined_text and len(w) > 2)
    score += min(overlap * 1.5, 8)  # cap at 8

    # Penalise very short titles (likely non-content pages)
    if len(title) < 15:
        score -= 3

    # Bonus for numeric patterns in URL (often listing IDs)
    if re.search(r"\d{5,}", url):
        score += 3

    return score


def filter_and_rank(
    results: list[SearchResult],
    user_query: str,
    allowed_domains: list[str],
    min_score: float = 5.0,
    max_results: int = 30,
) -> list[SearchResult]:
    """
    Score, filter, and rank search results.

    Args:
        results:         Raw SearchResult list from SearXNG client.
        user_query:      The original user search string.
        allowed_domains: Only results from these domains are kept.
        min_score:       Minimum score to include a result.
        max_results:     Maximum output size.

    Returns:
        Ranked list of SearchResult objects (best first).
    """
    scored: list[tuple[float, SearchResult]] = []

    for r in results:
        if not r.url:
            continue

        # Hard filter: must be from an allowed domain
        netloc = urlparse(r.url).netloc.lower()
        if not any(domain in netloc for domain in allowed_domains):
            continue

        s = _score(r, user_query, allowed_domains)
        r.score = round(s, 2)

        if s >= min_score:
            scored.append((s, r))

    # Sort descending
    scored.sort(key=lambda t: t[0], reverse=True)

    ranked = [r for _, r in scored[:max_results]]

    logger.info(
        "url_filter.results",
        total_input=len(results),
        passed_filter=len(ranked),
        min_score=min_score,
    )
    return ranked
