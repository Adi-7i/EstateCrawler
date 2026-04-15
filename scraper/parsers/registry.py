"""
Parser registry: maps domains to their specialized parser.
Falls back to GenericParser when no site-specific parser is registered.

To add a new domain parser:
    1. Create scraper/parsers/mysite.py implementing BaseParser protocol
    2. Register it below in _REGISTRY
"""
from __future__ import annotations

from scraper.normalizer.url import extract_domain
from scraper.parsers.base import BaseParser
from scraper.parsers.generic import GenericParser
from scraper.parsers.magicbricks import MagicBricksParser
from scraper.parsers.ninety_nine_acres import NinetyNineAcresParser
from scraper.utils.logging import get_logger

logger = get_logger(__name__)

# Domain → parser class mapping (order matters: most specific first)
_REGISTRY: dict[str, type] = {
    "magicbricks.com": MagicBricksParser,
    "99acres.com": NinetyNineAcresParser,
}

_GENERIC = GenericParser()


class ParserRegistry:
    """
    Look up the appropriate parser for a URL.
    Falls back to GenericParser for unregistered domains.
    """

    @staticmethod
    def get_parser(url: str) -> BaseParser:
        domain = extract_domain(url)
        parser_class = _REGISTRY.get(domain)
        if parser_class:
            logger.debug("parser.registry.match", url=url, domain=domain, parser=parser_class.__name__)
            return parser_class()
        logger.debug("parser.registry.fallback", url=url, domain=domain)
        return _GENERIC

    @staticmethod
    def registered_domains() -> list[str]:
        return list(_REGISTRY.keys())

    @staticmethod
    def register(domain: str, parser_class: type) -> None:
        """Dynamically register a new parser at runtime."""
        _REGISTRY[domain] = parser_class
        logger.info("parser.registry.registered", domain=domain, parser=parser_class.__name__)
