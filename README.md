# Property Scraper

A professional, modular Python property scraper that discovers listing URLs via a self-hosted **SearXNG** instance, renders pages with **Playwright**, and extracts structured property data (including image URLs) from **MagicBricks** and **99acres** into clean JSON/JSONL output.

---

## Architecture Overview

```
User Query
    │
    ▼
SearXNG Discovery          ← https://searxng.cynerza.in/search?format=json
    │  (query variants + site: filters)
    ▼
URL Filter & Ranker        ← DETAIL / LISTING / NOISE scoring
    │
    ▼
Scrapy + Playwright        ← headless Chromium, XHR capture, autothrottle
    │
    ▼
Parser Registry            ← MagicBricks / 99acres / Generic fallback
    │  (JS blobs + HTML selectors + XHR payloads)
    ▼
Normalizer + Validator     ← price/area/text normalization, sanity checks
    │
    ▼
JSON + JSONL Export        ← ./output/<run_id>/results.json
```

---

## Project Structure

```
scarper/
├── pyproject.toml              # dependencies + entry point
├── config/
│   ├── defaults.yaml           # default settings (YAML)
│   └── settings.py             # Pydantic Settings (env-driven)
├── scraper/
│   ├── cli.py                  # CLI entry point (argparse)
│   ├── runner.py               # top-level orchestrator
│   ├── discovery/
│   │   ├── client.py           # SearXNG async HTTP client
│   │   ├── query_builder.py    # query variant generation
│   │   └── url_filter.py       # URL classifier + ranker
│   ├── parsers/
│   │   ├── base.py             # BaseParser protocol
│   │   ├── generic.py          # universal HTML/JSON-LD parser
│   │   ├── magicbricks.py      # MagicBricks-specific parser
│   │   ├── ninety_nine_acres.py # 99acres-specific parser
│   │   ├── image_extractor.py  # multi-source image URL extractor
│   │   └── registry.py         # domain → parser mapping
│   ├── crawl/
│   │   ├── settings.py         # Scrapy settings
│   │   ├── middlewares.py      # raw HTML save, failed URL logging
│   │   ├── pipelines.py        # normalize → validate → dedup → export
│   │   └── spiders/
│   │       └── property_spider.py  # main Scrapy spider
│   ├── models/
│   │   ├── enums.py            # PropertyType, DealerType, AreaUnit
│   │   ├── search_result.py    # SearXNG result model
│   │   └── property_item.py    # Scrapy Item + Pydantic model
│   ├── normalizer/
│   │   ├── price.py            # ₹85 Lac → 8_500_000.0
│   │   ├── area.py             # "1250 sqft" → (1250.0, "sqft")
│   │   ├── text.py             # whitespace/HTML entity cleaning
│   │   └── url.py              # absolutize, strip tracking params
│   ├── validator/
│   │   └── property_validator.py
│   ├── exporters/
│   │   ├── json_exporter.py
│   │   └── jsonl_exporter.py
│   └── utils/
│       ├── logging.py          # structlog setup
│       ├── patterns.py         # compiled regex patterns
│       └── dedup.py            # URL + image deduplication
└── tests/
    ├── conftest.py             # shared fixtures + response factory
    ├── test_normalizer.py
    ├── test_url_filter.py
    └── test_parsers/
        ├── test_generic.py
        ├── test_magicbricks.py
        └── test_ninety_nine_acres.py
```

---

## Requirements

- Python ≥ 3.11
- A reachable **SearXNG** instance with `format=json` enabled in `settings.yml`

---

## Setup

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install the package and all dependencies
pip install -e ".[dev]"

# 3. Install the Playwright browser
playwright install chromium

# 4. Verify your SearXNG instance is reachable
curl "https://searxng.cynerza.in/search?q=test&format=json" | head -c 200
```

> **SearXNG JSON mode:** If you see `403 Forbidden`, you need to enable JSON format
> in the SearXNG instance's `settings.yml`:
> ```yaml
> search:
>   formats:
>     - html
>     - json   # ← add this
> ```

---

## Running

### Basic usage

```bash
# Using the installed CLI entry point
scraper "3 bhk flat noida sector 62"

# Or as a Python module
python -m scraper "3 bhk flat noida sector 62"
```

### Common options

```bash
# Restrict to one domain
scraper "2 bhk apartment gurgaon under 80 lakh" --domains 99acres.com

# Limit results and change output directory
scraper "villa bangalore" --max-results 10 --output-dir ./my_output

# Debug mode: verbose logs + save raw HTML
scraper "plot for sale pune" --log-level DEBUG --save-html

# Alternative SearXNG instance
scraper "1 bhk flat mumbai" --searxng-url https://my.searxng.example.com

# JSON-only output (no JSONL)
scraper "flat in hyderabad" --no-jsonl
```

### Configuration via environment variables

Every config value can be overridden with a `SCRAPER_` prefixed environment variable:

```bash
export SCRAPER_SEARXNG_BASE_URL="https://searxng.cynerza.in"
export SCRAPER_SCRAPING_PLAYWRIGHT_HEADLESS="true"
export SCRAPER_SCRAPING_DOWNLOAD_DELAY="3.0"
export SCRAPER_LOGGING_LEVEL="DEBUG"
export SCRAPER_EXPORT_OUTPUT_DIR="./results"
```

---

## Output

Results are written to `./output/<run_id>/`:

```
output/
└── run_1713180000/
    ├── results.json     ← pretty-printed JSON array
    └── results.jsonl    ← one JSON object per line (streaming-safe)
```

### Sample output record

```json
{
  "query": "3 bhk flat noida sector 62",
  "source_site": "magicbricks.com",
  "listing_url": "https://www.magicbricks.com/propertyDetails/3-BHK-Sector-62-MBID9876543",
  "canonical_url": "https://www.magicbricks.com/propertyDetails/3-BHK-Sector-62-MBID9876543",
  "property_id": "MB9876543",
  "title": "3 BHK Multistorey Apartment in Sector 62, Noida",
  "description": "Well maintained property in prime location.",
  "property_type": "apartment",
  "city": "Noida",
  "locality": "Sector 62",
  "address": null,
  "bedrooms": 3,
  "bathrooms": 2,
  "balconies": null,
  "area_raw": "1250 sqft",
  "area_value": 1250.0,
  "area_unit": "sqft",
  "price_raw": "₹85 Lac",
  "price_value": 8500000.0,
  "currency": "INR",
  "amenities": ["Parking", "Gym", "Swimming Pool"],
  "dealer_name": "ABC Properties",
  "dealer_type": "dealer",
  "phone_numbers": [],
  "images": [
    "https://img.staticmb.com/property/abc_main.jpg",
    "https://img.staticmb.com/property/abc_interior.jpg"
  ],
  "floor_plan_urls": [],
  "brochure_urls": [],
  "jsonld": null,
  "raw_api_payloads": [],
  "search_result": {
    "url": "https://www.magicbricks.com/propertyDetails/...",
    "title": "3 BHK Flat in Sector 62...",
    "content": "Well maintained 3 BHK flat...",
    "engine": "google",
    "score": 28.5
  },
  "scraped_at": "2026-04-15T05:30:00+00:00",
  "notes": []
}
```

---

## Running Tests

```bash
# All tests
pytest tests/ -v

# Just normalizer tests
pytest tests/test_normalizer.py -v

# Just URL filter tests
pytest tests/test_url_filter.py -v

# Parser tests only
pytest tests/test_parsers/ -v

# With coverage
pip install pytest-cov
pytest tests/ --cov=scraper --cov-report=term-missing
```

---

## Extending with a New Domain Parser

1. Create `scraper/parsers/housing.py` implementing the `BaseParser` protocol:
   ```python
   class HousingParser:
       name = "housing"
       domain_patterns = ["housing.com"]

       def can_handle(self, url: str) -> bool:
           return "housing.com" in url

       def extract(self, response, query, xhr_payloads):
           ...
   ```

2. Register it in `scraper/parsers/registry.py`:
   ```python
   from scraper.parsers.housing import HousingParser

   _REGISTRY["housing.com"] = HousingParser
   ```

3. Add `housing.com` to `allowed_domains` in `config/defaults.yaml` or via `--domains`.

---

## Brittle Selectors & Fallback Notes

| Site | Source | Risk | Fallback |
|---|---|---|---|
| MagicBricks | `window.__INITIAL_DATA__` JS blob | Renames with releases | HTML selectors + generic |
| MagicBricks | `.pdTitle`, `.mb-price` CSS classes | Redesigns change class names | JS blob → generic text regex |
| MagicBricks | Gallery `data-src` on `.gallery-img` | Lazy-load attr name may change | `og:image` → embedded JSON |
| 99acres | `script#__NEXT_DATA__` JSON | Next.js page props structure shifts | JS blob patterns → HTML |
| 99acres | `__NEXT_DATA__.props.pageProps.propertyData` | Key path changes between versions | Search all pageProps for price/bedrooms |
| 99acres | CSS `.priceVal`, `.areaVal` | React re-renders change class names | `[itemprop="price"]` → text regex |
| Both | Phone numbers | Hidden behind JS "reveal" interaction | Not extracted in Phase 1 |
| Both | Full-size images vs thumbnails | Dimension params in CDN URLs | Strip `?dim=`, `?width=` query params |

### If extraction fails on a live page

1. Run with `--save-html --log-level DEBUG` to preserve the raw HTML.
2. Check `./output/<run_id>/raw_html/` for the saved page.
3. Inspect which JS data blobs or selectors are present in the captured HTML.
4. Update the relevant extractor and add a test fixture.

---

## Logs

Structured logs are written to `./logs/scraper.log` (JSON format) and stdout (coloured console):

```
./logs/
├── scraper.log        ← full structured JSON log
└── failed_urls.log    ← tab-separated: URL<TAB>reason
```

Key log events to watch:
- `searxng.request` — discovery query fired
- `url_filter.results` — how many URLs passed the filter
- `spider.request` — each URL being crawled
- `parser.magicbricks.extracted` / `parser.99acres.extracted` — extraction results
- `parse.image` — image count per page
- `export.json.written` — final output location
- `request.failed` — failed URLs with error type

---

## Troubleshooting

| Problem | Likely Cause | Fix |
|---|---|---|
| `SearXNGError: 403 Forbidden` | `format=json` not enabled | Add `json` to `search.formats` in SearXNG `settings.yml` |
| `SearXNGError: returned HTML` | Same as above | Same fix |
| `No results from SearXNG` | Instance unreachable or query too restrictive | Check `--searxng-url`, try a broader query |
| `0 URLs passed filter` | All results scored below threshold | Lower `min_score_threshold` in `defaults.yaml` or try `--log-level DEBUG` to inspect scores |
| `No images extracted` | Site using non-standard lazy-load attr | Check saved HTML; update `LAZY_ATTRS` in `image_extractor.py` |
| Pages load but data is empty | JS data key path changed | Inspect raw HTML; update JS blob regex in parser |
| Playwright timeout | Page too slow or JS-heavy | Increase `navigation_timeout` in config or `--log-level DEBUG` |
# EstateCrawler
