"""
Main Scrapy spider: PropertySpider.

Receives a list of pre-filtered URLs from the discovery layer,
decides per-URL whether to use Playwright rendering, captures
XHR/fetch API payloads, and routes each response through the
parser registry.
"""
from __future__ import annotations

import asyncio
import json
from typing import Any, Generator
from urllib.parse import urlparse

import scrapy
from scrapy import signals
from scrapy.http import Request, Response
from scrapy_playwright.page import PageMethod

from config.settings import get_config
from scraper.models.property_item import PropertyItem
from scraper.normalizer.url import extract_domain
from scraper.parsers.registry import ParserRegistry
from scraper.utils.logging import get_logger, FailedURLLogger

logger = get_logger(__name__)


class PropertySpider(scrapy.Spider):
    """
    Crawls a pre-determined list of property detail page URLs.

    Constructor args (passed by runner.py via CrawlerProcess):
        target_urls: list[dict]   — [{url, search_result}]
        query:       str          — original user search query
        run_id:      str          — unique run identifier for export naming
    """

    name = "property"
    custom_settings = {
        "SCRAPY_SETTINGS_MODULE": "scraper.crawl.settings",
    }

    def __init__(
        self,
        target_urls: list[dict] | None = None,
        query: str = "",
        run_id: str = "",
        *args: Any,
        **kwargs: Any,
    ) -> None:
        super().__init__(*args, **kwargs)
        self.target_urls: list[dict] = target_urls or []
        self.query = query
        self.run_id = run_id
        self._cfg = get_config().scraping
        self._failed_log = FailedURLLogger(get_config().logging.failed_urls_log)

    # ------------------------------------------------------------------
    # Start requests
    # ------------------------------------------------------------------

    def start_requests(self) -> Generator[Request, None, None]:
        for entry in self.target_urls:
            url = entry.get("url", "")
            if not url:
                continue

            domain = extract_domain(url)
            use_playwright = self._should_use_playwright(domain)
            capture_xhr = domain in self._cfg.capture_xhr_for

            meta: dict[str, Any] = {
                "search_result": entry.get("search_result", {}),
                "playwright": use_playwright,
                "playwright_context": "default",
                "handle_httpstatus_list": [403, 404, 429, 500, 503],
            }

            if use_playwright:
                meta["playwright_include_page"] = capture_xhr
                meta["playwright_page_methods"] = [
                    PageMethod(
                        "wait_for_load_state",
                        self._cfg.page_load_wait,
                        timeout=self._cfg.navigation_timeout,
                    ),
                ]

            logger.info(
                "spider.request",
                url=url,
                playwright=use_playwright,
                capture_xhr=capture_xhr,
            )

            yield scrapy.Request(
                url=url,
                callback=self.parse_property,
                errback=self.handle_error,
                meta=meta,
                dont_filter=False,
            )

    # ------------------------------------------------------------------
    # Response handler
    # ------------------------------------------------------------------

    async def parse_property(self, response: Response) -> Generator:
        url = response.url

        # Handle error status codes gracefully
        if response.status in (403, 404):
            logger.warning("spider.blocked_or_missing", url=url, status=response.status)
            self._failed_log.log(url, f"HTTP_{response.status}")
            return
        if response.status == 429:
            logger.warning("spider.rate_limited", url=url)
            self._failed_log.log(url, "HTTP_429_rate_limited")
            return

        # --- Capture XHR payloads via Playwright Page object ---
        xhr_payloads: list[dict] = []
        page = response.meta.get("playwright_page")
        if page:
            try:
                xhr_payloads = await self._capture_xhr(page, url)
            except Exception as exc:
                logger.warning("spider.xhr_capture_failed", url=url, error=str(exc))
            finally:
                try:
                    await page.close()
                except Exception:
                    pass

        # --- Route to appropriate parser ---
        parser = ParserRegistry.get_parser(url)
        search_result = response.meta.get("search_result", {})

        try:
            item: PropertyItem = parser.extract(response, self.query, xhr_payloads)
            item["search_result"] = search_result
            if not item.get("query"):
                item["query"] = self.query

            logger.info(
                "spider.parsed",
                url=url,
                parser=parser.name,
                images=len(item.get("images", [])),
                title=item.get("title", "")[:60],
            )
            yield item

        except Exception as exc:
            logger.error("spider.parse_error", url=url, error=str(exc), exc_info=True)
            self._failed_log.log(url, f"parse_error:{type(exc).__name__}")

    # ------------------------------------------------------------------
    # XHR capture
    # ------------------------------------------------------------------

    async def _capture_xhr(self, page, source_url: str) -> list[dict]:
        """
        Collect JSON API responses that were fired during page load.
        Only captures responses with application/json content-type
        from the same domain as the listing page.
        """
        captured: list[dict] = []
        source_domain = urlparse(source_url).netloc

        async def on_response(pw_response):
            try:
                content_type = pw_response.headers.get("content-type", "")
                resp_domain = urlparse(pw_response.url).netloc
                if (
                    "application/json" in content_type
                    and resp_domain == source_domain
                    and pw_response.status == 200
                ):
                    body = await pw_response.body()
                    if body and len(body) > 50:
                        data = json.loads(body)
                        captured.append(data)
                        logger.debug(
                            "spider.xhr_captured",
                            xhr_url=pw_response.url,
                            size=len(body),
                        )
            except Exception:
                pass  # XHR capture failures must never crash the spider

        page.on("response", on_response)

        # Small additional wait to let any lazy-loaded XHR complete
        try:
            await asyncio.sleep(1.5)
        except Exception:
            pass

        return captured

    # ------------------------------------------------------------------
    # Error handler
    # ------------------------------------------------------------------

    def handle_error(self, failure) -> None:
        url = failure.request.url
        error_type = failure.type.__name__ if failure.type else "unknown"
        logger.error("spider.request_failed", url=url, error=error_type)
        self._failed_log.log(url, error_type)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _should_use_playwright(self, domain: str) -> bool:
        return domain in self._cfg.use_playwright_for
