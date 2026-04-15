"""Models package."""
from scraper.models.enums import AreaUnit, DealerType, PropertyType
from scraper.models.property_item import PropertyData, PropertyItem
from scraper.models.search_result import SearchResult

__all__ = [
    "PropertyItem",
    "PropertyData",
    "SearchResult",
    "PropertyType",
    "DealerType",
    "AreaUnit",
]
