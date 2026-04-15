"""
Shared pytest fixtures for the property scraper test suite.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from scrapy.http import HtmlResponse, Request


# ── Paths ────────────────────────────────────────────────────────────────────

FIXTURES_DIR = Path(__file__).parent / "fixtures"


# ── Scrapy response factory ───────────────────────────────────────────────────

def make_response(url: str, html: str, status: int = 200) -> HtmlResponse:
    """Build a fake Scrapy HtmlResponse from a raw HTML string."""
    return HtmlResponse(
        url=url,
        body=html.encode("utf-8"),
        encoding="utf-8",
        request=Request(url=url),
        status=status,
    )


def make_response_from_file(url: str, fixture_name: str) -> HtmlResponse:
    """Load an HTML fixture file and return a fake Scrapy response."""
    path = FIXTURES_DIR / fixture_name
    html = path.read_text(encoding="utf-8")
    return make_response(url, html)


# ── Fixtures ──────────────────────────────────────────────────────────────────

@pytest.fixture
def magicbricks_url() -> str:
    return "https://www.magicbricks.com/propertyDetails/3-BHK-flat-Noida-Sector-62-AB12345"


@pytest.fixture
def ninety_nine_acres_url() -> str:
    return "https://www.99acres.com/3-bhk-flat-for-sale-in-noida-sector-62-iid-P12345678"


@pytest.fixture
def generic_url() -> str:
    return "https://example.in/property/3-bhk-flat-noida"


@pytest.fixture
def sample_query() -> str:
    return "3 bhk flat noida sector 62"


@pytest.fixture
def minimal_property_html() -> str:
    """Minimal HTML containing enough property signals to test generic extraction."""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>3 BHK Flat in Sector 62, Noida | Example</title>
        <meta name="description" content="Well maintained 3 BHK flat in Sector 62 Noida. Price ₹85 Lac.">
        <link rel="canonical" href="https://example.in/property/3-bhk-flat-noida" />
        <meta property="og:image" content="https://example.in/images/property1.jpg" />
    </head>
    <body>
        <h1>3 BHK Flat in Sector 62, Noida</h1>
        <p class="price">₹85 Lac</p>
        <p class="area">1,250 sqft</p>
        <p>3 BHK | 2 Bathrooms | 2 Balconies</p>
        <img src="https://example.in/images/main.jpg" alt="property" />
        <img data-src="https://example.in/images/interior.jpg" alt="interior" />
        <script type="application/ld+json">
        {
            "@context": "https://schema.org",
            "@type": "Product",
            "name": "3 BHK Flat in Sector 62, Noida",
            "description": "Well maintained 3 BHK flat.",
            "offers": {"price": "8500000", "priceCurrency": "INR"},
            "address": {"addressLocality": "Sector 62", "addressRegion": "Noida"}
        }
        </script>
    </body>
    </html>
    """


@pytest.fixture
def magicbricks_html_with_js_data() -> str:
    """MagicBricks-like HTML with embedded window.__INITIAL_DATA__ blob."""
    return """
    <!DOCTYPE html>
    <html>
    <head>
        <title>3 BHK Flat in Sector 62, Noida - MagicBricks</title>
        <meta property="og:image" content="https://img.staticmb.com/property1_main.jpg" />
    </head>
    <body>
        <h1 class="pdTitle">3 BHK Multistorey Apartment in Sector 62, Noida</h1>
        <script>
        window.__INITIAL_DATA__ = {
            "propertyData": {
                "propertyId": "MB9876543",
                "title": "3 BHK Multistorey Apartment in Sector 62, Noida",
                "price_display": "₹85 Lac",
                "carpet": "1250 sqft",
                "bedrooms": 3,
                "bathrooms": 2,
                "city": "Noida",
                "localityName": "Sector 62",
                "propertyType": "Multistorey Apartment",
                "description": "Well maintained property in prime location.",
                "amenities": ["Parking", "Gym", "Swimming Pool"],
                "postedBy": {"name": "ABC Properties", "type": "dealer"}
            }
        };
        </script>
        <img class="gallery-img" data-src="https://img.staticmb.com/property1_a.jpg" />
        <img class="gallery-img" data-src="https://img.staticmb.com/property1_b.jpg" />
    </body>
    </html>
    """


@pytest.fixture
def ninety_nine_acres_html_with_next_data() -> str:
    """99acres-like HTML with embedded __NEXT_DATA__ blob."""
    next_data = json.dumps({
        "props": {
            "pageProps": {
                "propertyData": {
                    "id": "99A1234567",
                    "name": "3 BHK Flat in Sector 62, Noida",
                    "price_display": "₹90 Lac",
                    "carpet_area": "1300 sqft",
                    "bedrooms": 3,
                    "bathroom_num": 2,
                    "balcony_num": 1,
                    "city": "Noida",
                    "locality": "Sector 62",
                    "property_type": "Flat",
                    "description": "Spacious flat near metro.",
                    "amenities": [{"name": "Power Backup"}, {"name": "Lift"}],
                    "posted_by": {"name": "XYZ Realty", "type": "agent"},
                    "gallery": [
                        "https://imgcdn.99acres.com/media1/img_a.jpg",
                        "https://imgcdn.99acres.com/media1/img_b.jpg"
                    ]
                }
            }
        }
    })
    return f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>3 BHK Flat in Sector 62, Noida - 99acres</title>
    </head>
    <body>
        <h1 itemprop="name">3 BHK Flat in Sector 62, Noida</h1>
        <script id="__NEXT_DATA__" type="application/json">{next_data}</script>
    </body>
    </html>
    """
