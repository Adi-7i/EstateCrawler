"""
Custom Scrapy middlewares.

RawHTMLSaveMiddleware  — optionally saves raw HTML for debugging.
FailedURLMiddleware    — logs failed requests to the failed URLs log.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from urllib.parse import urlparse

from scrapy import signals
from scrapy.http import Request, Response
from scrapy.spiders import Spider

from config.settings import get_config
from scraper.utils.logging import get_logger, FailedURLLogger

logger = get_logger(__name__)


class RawHTMLSaveMiddleware:
    """
    If export.save_raw_html is True, saves each Playwright response's HTML
    to export.raw_html_dir/<safe_filename>.html for debugging failed parsers.
    """

    def __init__(self):
        cfg = get_config().export
        self.enabled = cfg.save_raw_html
        self.out_dir = Path(cfg.raw_html_dir)
        if self.enabled:
            self.out_dir.mkdir(parents=True, exist_ok=True)

    @classmethod
    def from_crawler(cls, crawler):
        return cls()

    def process_response(self, request: Request, response: Response, spider: Spider) -> Response:
        if self.enabled and request.meta.get("playwright"):
            safe = re.sub(r"[^\w\-]", "_", urlparse(response.url).path.strip("/"))[:80]
            path = self.out_dir / f"{safe or 'index'}.html"
            try:
                path.write_bytes(response.body)
                logger.debug("raw_html.saved", path=str(path), url=response.url)
            except Exception as exc:
                logger.warning("raw_html.save_failed", url=response.url, error=str(exc))
        return response


class FailedURLMiddleware:
    """
    Spider middleware that intercepts errback calls and writes
    failed URLs to the failed-urls log file.
    """

    def __init__(self):
        cfg = get_config().logging
        self._failed_log = FailedURLLogger(cfg.failed_urls_log)

    @classmethod
    def from_crawler(cls, crawler):
        o = cls()
        crawler.signals.connect(o.spider_error, signal=signals.spider_error)
        return o

    def process_spider_exception(self, response, exception, spider):
        self._failed_log.log(response.url, type(exception).__name__)
        logger.warning(
            "request.failed",
            url=response.url,
            error=str(exception),
        )
        return None  # let Scrapy handle it (drop the item)

    def spider_error(self, failure, response, spider):
        url = getattr(response, "url", "unknown")
        self._failed_log.log(url, str(failure.type.__name__))
