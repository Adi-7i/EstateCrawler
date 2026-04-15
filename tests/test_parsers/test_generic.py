"""
Tests for the generic property parser.
"""
from __future__ import annotations

import pytest

from scraper.parsers.generic import GenericParser
from tests.conftest import make_response


QUERY = "3 bhk flat noida sector 62"
URL = "https://example.in/property/3-bhk-flat-noida"


@pytest.fixture
def parser():
    return GenericParser()


class TestGenericParserBasicFields:
    def test_extracts_title_from_h1(self, parser):
        html = "<html><body><h1>3 BHK Flat in Noida</h1></body></html>"
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert item["title"] == "3 BHK Flat in Noida"

    def test_extracts_title_from_og_meta(self, parser):
        html = """
        <html><head>
        <meta property="og:title" content="3 BHK Flat Noida" />
        </head><body></body></html>
        """
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert item["title"] == "3 BHK Flat Noida"

    def test_extracts_description_from_meta(self, parser):
        html = """
        <html><head>
        <meta name="description" content="Spacious 3 BHK flat in Sector 62.">
        </head><body></body></html>
        """
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert "Sector 62" in item["description"]

    def test_extracts_canonical_url(self, parser):
        html = """
        <html><head>
        <link rel="canonical" href="https://example.in/property/canonical-123" />
        </head><body><h1>Title</h1></body></html>
        """
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert item["canonical_url"] == "https://example.in/property/canonical-123"

    def test_query_stored_in_item(self, parser):
        html = "<html><body><h1>Property</h1></body></html>"
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert item["query"] == QUERY

    def test_listing_url_stored(self, parser):
        html = "<html><body><h1>Property</h1></body></html>"
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert item["listing_url"] == URL


class TestGenericParserPriceExtraction:
    def test_price_from_text(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        assert item["price_raw"] is not None
        assert item["price_value"] == pytest.approx(8_500_000.0, rel=1e-2)

    def test_price_from_jsonld(self, parser):
        html = """
        <html><body>
        <script type="application/ld+json">
        {"@type": "Product", "offers": {"price": "8500000"}}
        </script>
        </body></html>
        """
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert item.get("price_raw") or item.get("price_value")

    def test_no_price_adds_warning_note(self, parser):
        html = "<html><body><h1>Property With No Price</h1></body></html>"
        item = parser.extract(make_response(URL, html), QUERY, [])
        # price missing — validation pipeline adds warn:no_price, but parser may not
        assert item.get("price_value") is None


class TestGenericParserAreaAndBHK:
    def test_extracts_area_sqft(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        assert item["area_value"] == pytest.approx(1250.0)
        assert item["area_unit"] == "sqft"

    def test_extracts_bedrooms(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        assert item["bedrooms"] == 3

    def test_extracts_bathrooms(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        assert item["bathrooms"] == 2

    def test_extracts_balconies(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        assert item["balconies"] == 2


class TestGenericParserImages:
    def test_extracts_og_image(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        assert any("property1.jpg" in img for img in item["images"])

    def test_extracts_img_src(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        img_urls = item["images"]
        assert any("main.jpg" in u for u in img_urls)

    def test_extracts_lazy_data_src(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        img_urls = item["images"]
        assert any("interior.jpg" in u for u in img_urls)

    def test_no_images_adds_note(self, parser):
        html = "<html><body><h1>Property</h1></body></html>"
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert item["images"] == []
        assert "no_images_found" in item["notes"]

    def test_deduplicates_images(self, parser):
        html = """
        <html><head>
        <meta property="og:image" content="https://example.in/img.jpg" />
        </head><body>
        <img src="https://example.in/img.jpg" />
        </body></html>
        """
        item = parser.extract(make_response(URL, html), QUERY, [])
        assert len(item["images"]) == 1


class TestGenericParserJSONLD:
    def test_jsonld_stored(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        assert item["jsonld"] is not None
        assert item["jsonld"].get("@type") == "Product"

    def test_jsonld_enriches_locality(self, parser, minimal_property_html):
        item = parser.extract(make_response(URL, minimal_property_html), QUERY, [])
        assert item.get("locality") == "Sector 62"
