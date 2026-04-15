"""
Tests for normalizer modules: price, area, text, url.
"""
from __future__ import annotations

import pytest

from scraper.normalizer.price import normalize_price, extract_price_raw
from scraper.normalizer.area import normalize_area
from scraper.normalizer.text import clean_text, clean_list, first_non_empty
from scraper.normalizer.url import make_absolute, clean_url, extract_domain


# ── Price normalizer ──────────────────────────────────────────────────────────

class TestNormalizePrice:
    @pytest.mark.parametrize("raw, expected", [
        ("₹85 Lac",          8_500_000.0),
        ("₹ 1.25 Cr",        12_500_000.0),
        ("Rs. 80 Lakh",       8_000_000.0),
        ("80 lakh",           8_000_000.0),
        ("1.5 crore",         15_000_000.0),
        ("₹ 45,00,000",       4_500_000.0),
        ("Rs 2.75 Cr",        27_500_000.0),
        ("50L",               5_000_000.0),
        ("₹50 lac",           5_000_000.0),
        ("INR 1.2 Cr",        12_000_000.0),
    ])
    def test_valid_prices(self, raw, expected):
        result = normalize_price(raw)
        assert result == pytest.approx(expected, rel=1e-3), f"Failed for: {raw!r}"

    @pytest.mark.parametrize("raw", [
        None, "", "  ", "contact for price", "call now", "₹0",
    ])
    def test_invalid_or_empty(self, raw):
        assert normalize_price(raw) is None

    def test_too_low_returns_none(self):
        # ₹500 is implausibly low for property
        assert normalize_price("₹500") is None

    def test_extract_price_raw(self):
        text = "3 BHK flat for ₹85 Lac in Noida"
        result = extract_price_raw(text)
        assert result is not None
        assert "85" in result

    def test_extract_price_raw_not_found(self):
        assert extract_price_raw("no price here") is None


# ── Area normalizer ───────────────────────────────────────────────────────────

class TestNormalizeArea:
    @pytest.mark.parametrize("raw, val, unit", [
        ("1,250 sqft",      1250.0, "sqft"),
        ("1250 sqft",       1250.0, "sqft"),
        ("1250 sq.ft",      1250.0, "sqft"),
        ("116 sq m",        116.0,  "sqm"),
        ("150 sq. yards",   150.0,  "sqyd"),
        ("2.5 acres",       2.5,    "acres"),
        ("1300 sft",        1300.0, "sqft"),
        ("800 Sq.Ft.",      800.0,  "sqft"),
    ])
    def test_valid_areas(self, raw, val, unit):
        result_val, result_unit = normalize_area(raw)
        assert result_val == pytest.approx(val, rel=1e-3)
        assert result_unit == unit

    @pytest.mark.parametrize("raw", [None, "", "N/A", "call for details"])
    def test_invalid(self, raw):
        val, unit = normalize_area(raw)
        assert val is None
        assert unit is None

    def test_comma_separated_number(self):
        val, unit = normalize_area("1,500 sqft")
        assert val == 1500.0

    def test_decimal_area(self):
        val, unit = normalize_area("1150.5 sqft")
        assert val == pytest.approx(1150.5)


# ── Text normalizer ───────────────────────────────────────────────────────────

class TestCleanText:
    def test_strips_whitespace(self):
        assert clean_text("  hello  ") == "hello"

    def test_collapses_spaces(self):
        assert clean_text("hello   world") == "hello world"

    def test_unescapes_html(self):
        assert clean_text("price &amp; area") == "price & area"
        assert clean_text("&lt;b&gt;test&lt;/b&gt;") == "<b>test</b>"

    def test_removes_zero_width(self):
        result = clean_text("hello\u200bworld")
        assert "\u200b" not in result
        assert "helloworld" in result

    def test_replaces_nbsp(self):
        result = clean_text("price\xa0per\xa0sqft")
        assert "\xa0" not in result

    def test_none_returns_none(self):
        assert clean_text(None) is None

    def test_empty_string_returns_none(self):
        assert clean_text("   ") is None

    def test_collapses_newlines(self):
        text = "line1\n\n\n\nline2"
        result = clean_text(text)
        assert "\n\n\n" not in result

    def test_unicode_normalization(self):
        # NFC normalization: composed form
        result = clean_text("caf\u00e9")
        assert result == "café"


class TestCleanList:
    def test_cleans_each_item(self):
        result = clean_list(["  Gym  ", "  Pool ", ""])
        assert result == ["Gym", "Pool"]

    def test_removes_empty(self):
        result = clean_list(["", "  ", "Parking"])
        assert result == ["Parking"]

    def test_empty_list(self):
        assert clean_list([]) == []

    def test_none_returns_empty(self):
        assert clean_list(None) == []


class TestFirstNonEmpty:
    def test_returns_first_valid(self):
        assert first_non_empty(None, "", "  hello  ", "world") == "hello"

    def test_all_empty_returns_none(self):
        assert first_non_empty(None, "", "   ") is None

    def test_single_valid(self):
        assert first_non_empty("value") == "value"


# ── URL normalizer ────────────────────────────────────────────────────────────

class TestMakeAbsolute:
    def test_already_absolute(self):
        url = "https://example.com/img.jpg"
        assert make_absolute(url, "https://base.com") == url

    def test_relative_path(self):
        result = make_absolute("/images/photo.jpg", "https://example.com/page")
        assert result == "https://example.com/images/photo.jpg"

    def test_protocol_relative(self):
        result = make_absolute("//cdn.example.com/img.jpg", "https://example.com")
        assert result == "https://cdn.example.com/img.jpg"

    def test_empty_returns_empty(self):
        assert make_absolute("", "https://example.com") == ""


class TestCleanUrl:
    def test_removes_utm_params(self):
        url = "https://example.com/page?utm_source=google&id=123"
        result = clean_url(url)
        assert "utm_source" not in result
        assert "id=123" in result

    def test_removes_fragment(self):
        # urlunparse drops fragments
        url = "https://example.com/page#section"
        result = clean_url(url)
        assert "#section" not in result

    def test_upgrades_http_to_https(self):
        url = "http://magicbricks.com/property/123"
        result = clean_url(url)
        assert result.startswith("https://")


class TestExtractDomain:
    @pytest.mark.parametrize("url, domain", [
        ("https://www.magicbricks.com/property/123", "magicbricks.com"),
        ("https://www.99acres.com/listing/456",      "99acres.com"),
        ("https://housing.com/sale/xyz",             "housing.com"),
    ])
    def test_known_domains(self, url, domain):
        assert extract_domain(url) == domain
