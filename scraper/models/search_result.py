"""
Pydantic model for SearXNG search results.
"""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    """One result entry from SearXNG JSON API."""

    url: str
    title: str = ""
    content: str = ""          # SearXNG uses 'content' for the snippet
    engine: str = ""
    category: str = ""
    score: float = 0.0         # computed ranking score added by url_filter

    @property
    def snippet(self) -> str:
        return self.content

    def to_dict(self) -> dict:
        return self.model_dump()
