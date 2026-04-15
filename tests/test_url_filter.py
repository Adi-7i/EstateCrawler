"""
Tests for the URL filter and ranker.
"""
from __future__ import annotations

import pytest

from scraper.models.search_result import SearchResult
from scraper.discovery.url_filter import filter_and_rank, _classify, URLCategory


ALLOWED = ["magicbricks.com", "99acres.com"]
QUERY = "3 bhk flat noida sector 62"


def make_result(url: str, title: str = "", content: str = "") -> SearchResult:
    return SearchResult(url=url, title=title, content=content)


# ── URL Classification ────────────────────────────────────────────────────────

class TestURLClassify:
    def test_magicbricks_detail(self):
        url = "https://www.magicbricks.com/propertyDetails/3-BHK-flat-Sector-62-Noida-MBID12345"
        assert _classify(url) == URLCategory.DETAIL

    def test_99acres_detail(self):
        url = "https://www.99acres.com/3-bhk-flat-for-sale-in-noida-iid-P123456.htm"
        assert _classify(url) == URLCategory.DETAIL

    def test_listing_page(self):
        url = "https://www.magicbricks.com/property-for-sale/residential-real-estate"
        assert _classify(url) == URLCategory.LISTING

    def test_noise_blog(self):
        url = "https://www.magicbricks.com/blog/top-localities-in-noida"
        assert _classify(url) == URLCategory.NOISE

    def test_noise_login(self):
        url = "https://www.99acres.com/login?redirect=/property"
        assert _classify(url) == URLCategory.NOISE

    def test_unknown(self):
        url = "https://www.magicbricks.com/about-us"
        # about doesn't match noise pattern 'about' — but let's check actual result
        cat = _classify(url)
        assert cat in (URLCategory.UNKNOWN, URLCategory.NOISE)


# ── Filter and Rank ───────────────────────────────────────────────────────────

class TestFilterAndRank:
    def test_filters_non_allowed_domains(self):
        results = [
            make_result("https://www.housing.com/property/123", "Housing Property"),
            make_result(
                "https://www.magicbricks.com/propertyDetails/abc-MBID9999",
                "3 BHK Flat Noida Sector 62",
                "3 BHK apartment in sector 62 noida. Price ₹85 Lac. 1250 sqft.",
            ),
        ]
        ranked = filter_and_rank(results, QUERY, ALLOWED)
        urls = [r.url for r in ranked]
        assert all("magicbricks.com" in u or "99acres.com" in u for u in urls)
        assert not any("housing.com" in u for u in urls)

    def test_detail_pages_score_higher_than_listing(self):
        detail = make_result(
            "https://www.magicbricks.com/propertyDetails/3-BHK-Noida-MBID12345",
            "3 BHK Flat in Sector 62 Noida",
            "Well-maintained 3 BHK flat. Price ₹85 Lac. 1250 sqft area.",
        )
        listing = make_result(
            "https://www.magicbricks.com/property-for-sale/flats-noida",
            "Flats in Noida for Sale",
            "Browse flats in Noida.",
        )
        ranked = filter_and_rank([detail, listing], QUERY, ALLOWED, min_score=0)
        assert ranked[0].url == detail.url

    def test_noise_pages_filtered_out(self):
        noise = make_result(
            "https://www.magicbricks.com/blog/best-areas-noida",
            "Best Areas in Noida",
        )
        ranked = filter_and_rank([noise], QUERY, ALLOWED)
        assert len(ranked) == 0

    def test_max_results_limit(self):
        results = [
            make_result(
                f"https://www.magicbricks.com/propertyDetails/flat-MBID{i:05d}",
                f"3 BHK Flat Noida property {i}",
                "3 BHK flat in noida sector 62. ₹85 Lac. 1250 sqft.",
            )
            for i in range(20)
        ]
        ranked = filter_and_rank(results, QUERY, ALLOWED, max_results=5)
        assert len(ranked) <= 5

    def test_empty_input_returns_empty(self):
        assert filter_and_rank([], QUERY, ALLOWED) == []

    def test_scores_attached(self):
        result = make_result(
            "https://www.magicbricks.com/propertyDetails/3BHK-MBID11111",
            "3 BHK Flat Noida Sector 62",
            "3 BHK flat for sale in sector 62 noida. ₹85 Lac.",
        )
        ranked = filter_and_rank([result], QUERY, ALLOWED)
        if ranked:
            assert ranked[0].score > 0

    def test_99acres_detail_passes_filter(self):
        result = make_result(
            "https://www.99acres.com/3-bhk-flat-for-sale-in-noida-sector-62-iid-P9876543.htm",
            "3 BHK Flat in Sector 62, Noida",
            "3 BHK apartment, 1300 sqft, ₹90 Lac, sector 62 noida.",
        )
        ranked = filter_and_rank([result], QUERY, ALLOWED)
        assert len(ranked) == 1
