"""
Tests for the MagicBricks-specific parser.
"""
from __future__ import annotations

import pytest

from scraper.parsers.magicbricks import MagicBricksParser
from tests.conftest import make_response

QUERY = "3 bhk flat noida sector 62"
MB_URL = "https://www.magicbricks.com/propertyDetails/3-BHK-flat-Sector-62-Noida-MBID12345"


@pytest.fixture
def parser():
    return MagicBricksParser()


class TestMagicBricksParserDomainHandling:
    def test_can_handle_magicbricks_url(self, parser):
        assert parser.can_handle(MB_URL) is True

    def test_cannot_handle_other_domain(self, parser):
        assert parser.can_handle("https://www.99acres.com/property/123") is False

    def test_parser_name(self, parser):
        assert parser.name == "magicbricks"


class TestMagicBricksJSDataExtraction:
    """Tests using the embedded JS window.__INITIAL_DATA__ fixture."""

    def test_extracts_title_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["title"] is not None
        assert "3 BHK" in item["title"]

    def test_extracts_price_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["price_raw"] is not None
        assert "85" in item["price_raw"]
        assert item["price_value"] == pytest.approx(8_500_000.0, rel=1e-2)

    def test_extracts_area_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["area_value"] == pytest.approx(1250.0)
        assert item["area_unit"] == "sqft"

    def test_extracts_bedrooms_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["bedrooms"] == 3

    def test_extracts_city_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["city"] == "Noida"

    def test_extracts_locality_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["locality"] == "Sector 62"

    def test_extracts_amenities_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert "Parking" in item["amenities"]
        assert "Gym" in item["amenities"]

    def test_extracts_dealer_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["dealer_name"] == "ABC Properties"
        assert item["dealer_type"] == "dealer"

    def test_extracts_property_id_from_js(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["property_id"] == "MB9876543"

    def test_extracts_property_type(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["property_type"] == "apartment"


class TestMagicBricksImageExtraction:
    def test_extracts_og_image(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert any("property1_main.jpg" in u for u in item["images"])

    def test_extracts_gallery_data_src_images(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert any("property1_a.jpg" in u for u in item["images"])
        assert any("property1_b.jpg" in u for u in item["images"])

    def test_no_duplicate_images(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        lower_urls = [u.lower() for u in item["images"]]
        assert len(lower_urls) == len(set(lower_urls))

    def test_source_site_is_magicbricks(self, parser, magicbricks_html_with_js_data):
        item = parser.extract(
            make_response(MB_URL, magicbricks_html_with_js_data), QUERY, []
        )
        assert item["source_site"] == "magicbricks.com"


class TestMagicBricksXHREnrichment:
    def test_enrich_from_xhr_images(self, parser):
        html = "<html><body><h1>Property</h1></body></html>"
        xhr_payload = {
            "propertyData": {
                "title": "3 BHK XHR Property",
                "price_display": "₹70 Lac",
                "gallery": [
                    "https://img.staticmb.com/xhr_photo_1.jpg",
                    "https://img.staticmb.com/xhr_photo_2.jpg",
                ]
            }
        }
        item = parser.extract(make_response(MB_URL, html), QUERY, [xhr_payload])
        assert any("xhr_photo_1.jpg" in u for u in item["images"])

    def test_enrich_price_from_xhr(self, parser):
        html = "<html><body><h1>Property</h1></body></html>"
        xhr_payload = {"propertyData": {"price_display": "₹70 Lac", "bedrooms": 2}}
        item = parser.extract(make_response(MB_URL, html), QUERY, [xhr_payload])
        assert item["price_raw"] is not None
        assert item["price_value"] == pytest.approx(7_000_000.0, rel=1e-2)
