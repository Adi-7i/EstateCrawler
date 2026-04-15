"""
Tests for the 99acres-specific parser.
"""
from __future__ import annotations

import pytest

from scraper.parsers.ninety_nine_acres import NinetyNineAcresParser
from tests.conftest import make_response

QUERY = "3 bhk flat noida sector 62"
URL_99 = "https://www.99acres.com/3-bhk-flat-for-sale-in-noida-sector-62-iid-P1234567.htm"


@pytest.fixture
def parser():
    return NinetyNineAcresParser()


class TestNinetyNineAcresDomainHandling:
    def test_can_handle_url(self, parser):
        assert parser.can_handle(URL_99) is True

    def test_cannot_handle_other(self, parser):
        assert parser.can_handle("https://magicbricks.com/property/123") is False

    def test_parser_name(self, parser):
        assert parser.name == "99acres"


class TestNinetyNineAcresNextDataExtraction:
    """Tests using the embedded __NEXT_DATA__ fixture."""

    def test_extracts_title(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["title"] is not None
        assert "3 BHK" in item["title"]

    def test_extracts_price(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["price_raw"] is not None
        assert item["price_value"] == pytest.approx(9_000_000.0, rel=1e-2)

    def test_extracts_area(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["area_value"] == pytest.approx(1300.0)
        assert item["area_unit"] == "sqft"

    def test_extracts_bedrooms(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["bedrooms"] == 3

    def test_extracts_bathrooms(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["bathrooms"] == 2

    def test_extracts_balconies(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["balconies"] == 1

    def test_extracts_city(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["city"] == "Noida"

    def test_extracts_locality(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["locality"] == "Sector 62"

    def test_extracts_property_id(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["property_id"] == "99A1234567"

    def test_extracts_property_type(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["property_type"] == "apartment"  # "Flat" → apartment

    def test_extracts_dealer(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["dealer_name"] == "XYZ Realty"
        assert item["dealer_type"] == "agent"

    def test_extracts_amenities(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert "Power Backup" in item["amenities"]
        assert "Lift" in item["amenities"]

    def test_next_data_note_attached(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert "source:__NEXT_DATA__" in item["notes"]

    def test_warn_when_no_next_data(self, parser):
        html = "<html><body><h1>Property Without Next Data</h1></body></html>"
        item = parser.extract(make_response(URL_99, html), QUERY, [])
        assert "warn:no_next_data_found" in item["notes"]


class TestNinetyNineAcresImageExtraction:
    def test_extracts_gallery_images_from_next_data(
        self, parser, ninety_nine_acres_html_with_next_data
    ):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert any("img_a.jpg" in u for u in item["images"])
        assert any("img_b.jpg" in u for u in item["images"])

    def test_no_duplicate_images(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        lower_urls = [u.lower() for u in item["images"]]
        assert len(lower_urls) == len(set(lower_urls))

    def test_source_site_is_99acres(self, parser, ninety_nine_acres_html_with_next_data):
        item = parser.extract(
            make_response(URL_99, ninety_nine_acres_html_with_next_data), QUERY, []
        )
        assert item["source_site"] == "99acres.com"
