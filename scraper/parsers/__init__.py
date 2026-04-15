"""Parsers package."""
from scraper.parsers.base import BaseParser
from scraper.parsers.generic import GenericParser
from scraper.parsers.magicbricks import MagicBricksParser
from scraper.parsers.ninety_nine_acres import NinetyNineAcresParser
from scraper.parsers.registry import ParserRegistry
from scraper.parsers.image_extractor import ImageExtractor

__all__ = [
    "BaseParser",
    "GenericParser",
    "MagicBricksParser",
    "NinetyNineAcresParser",
    "ParserRegistry",
    "ImageExtractor",
]
