"""
Abstract base class (Protocol) for all property page parsers.
"""
from __future__ import annotations

from typing import Protocol, runtime_checkable

from scrapy.http import Response

from scraper.models.property_item import PropertyItem


@runtime_checkable
class BaseParser(Protocol):
    """
    Every site-specific parser must implement this protocol.

    Attributes:
        domain_patterns: List of domain strings this parser handles,
                         e.g. ["magicbricks.com"].
        name:            Human-readable parser name used in logs.
    """

    domain_patterns: list[str]
    name: str

    def can_handle(self, url: str) -> bool:
        """Return True if this parser can handle the given URL."""
        ...

    def extract(
        self,
        response: Response,
        query: str,
        xhr_payloads: list[dict],
    ) -> PropertyItem:
        """
        Extract property data from the page response.

        Args:
            response:      Scrapy Response object (HTML already loaded).
            query:         Original user search query string.
            xhr_payloads:  List of captured XHR/fetch JSON payloads from Playwright.

        Returns:
            Populated PropertyItem (may be partial on error).
        """
        ...
