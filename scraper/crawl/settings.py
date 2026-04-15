"""
Scrapy settings for the property scraper.
Configured for scrapy-playwright integration with autothrottle and retry.
"""
from config.settings import get_config

_cfg = get_config()
_scraping = _cfg.scraping
_logging = _cfg.logging

BOT_NAME = "property_scraper"

# ── scrapy-playwright required settings ─────────────────────────────────────
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"

DOWNLOAD_HANDLERS = {
    "http": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
    "https": "scrapy_playwright.handler.ScrapyPlaywrightDownloadHandler",
}

# ── Playwright ───────────────────────────────────────────────────────────────
PLAYWRIGHT_BROWSER_TYPE = "chromium"
PLAYWRIGHT_LAUNCH_OPTIONS = {
    "headless": _scraping.playwright_headless,
    "args": [
        "--disable-blink-features=AutomationControlled",
        "--no-sandbox",
        "--disable-dev-shm-usage",
    ],
}
PLAYWRIGHT_DEFAULT_NAVIGATION_TIMEOUT = _scraping.navigation_timeout
PLAYWRIGHT_MAX_CONTEXTS = 4
PLAYWRIGHT_MAX_PAGES_PER_CONTEXT = _scraping.concurrent_requests

# Let Playwright manage headers naturally (avoids mismatch with browser UA)
PLAYWRIGHT_PROCESS_REQUEST_HEADERS = None

# ── Concurrency & throttling ─────────────────────────────────────────────────
CONCURRENT_REQUESTS = _scraping.concurrent_requests
CONCURRENT_REQUESTS_PER_DOMAIN = 2
DOWNLOAD_DELAY = _scraping.download_delay
RANDOMIZE_DOWNLOAD_DELAY = True

AUTOTHROTTLE_ENABLED = _scraping.autothrottle_enabled
AUTOTHROTTLE_START_DELAY = 2.0
AUTOTHROTTLE_MAX_DELAY = 30.0
AUTOTHROTTLE_TARGET_CONCURRENCY = _scraping.autothrottle_target_concurrency
AUTOTHROTTLE_DEBUG = False

# ── Retry ────────────────────────────────────────────────────────────────────
RETRY_ENABLED = True
RETRY_TIMES = 3
RETRY_HTTP_CODES = [500, 502, 503, 504, 408, 429]
RETRY_BACKOFF_BASE = 2.0
RETRY_PRIORITY_ADJUST = -1

# ── HTTP ─────────────────────────────────────────────────────────────────────
ROBOTSTXT_OBEY = False           # property sites often block in robots.txt
USER_AGENT = None                # Let Playwright's browser UA take over
DEFAULT_REQUEST_HEADERS = {
    "Accept-Language": "en-IN,en;q=0.9",
    "Accept-Encoding": "gzip, deflate, br",
}
COOKIES_ENABLED = True
DOWNLOAD_TIMEOUT = 60

# ── Pipelines ────────────────────────────────────────────────────────────────
ITEM_PIPELINES = {
    "scraper.crawl.pipelines.NormalizationPipeline": 100,
    "scraper.crawl.pipelines.ValidationPipeline": 200,
    "scraper.crawl.pipelines.DeduplicationPipeline": 300,
    "scraper.crawl.pipelines.ExportPipeline": 400,
}

# ── Middlewares ──────────────────────────────────────────────────────────────
DOWNLOADER_MIDDLEWARES = {
    "scraper.crawl.middlewares.RawHTMLSaveMiddleware": 900,
}

SPIDER_MIDDLEWARES = {
    "scraper.crawl.middlewares.FailedURLMiddleware": 100,
}

# ── Logging ──────────────────────────────────────────────────────────────────
LOG_LEVEL = _logging.level
LOG_ENABLED = True
LOG_FORMAT = "%(asctime)s [%(name)s] %(levelname)s: %(message)s"

# ── Feed exports (disabled — ExportPipeline handles output) ──────────────────
FEEDS = {}

# ── Memory / performance ─────────────────────────────────────────────────────
MEMUSAGE_ENABLED = False
TELNETCONSOLE_ENABLED = False
