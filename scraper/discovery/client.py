"""
SearXNG discovery client.
Queries the self-hosted SearXNG instance at the configured base URL
using /search?format=json. Fails loudly if JSON format is unavailable.
"""
from __future__ import annotations

import asyncio
from typing import Optional

import httpx
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
)

from config.settings import get_config
from scraper.models.search_result import SearchResult
from scraper.utils.logging import get_logger

logger = get_logger(__name__)


class SearXNGError(RuntimeError):
    """Raised for unrecoverable SearXNG errors (e.g., JSON format disabled)."""


class SearXNGClient:
    """
    Async client for the SearXNG JSON search API.

    Usage:
        async with SearXNGClient() as client:
            results = await client.search("3 bhk flat noida", pages=2)
    """

    def __init__(self) -> None:
        cfg = get_config().searxng
        self._search_url = cfg.search_url
        self._format = cfg.format
        self._categories = cfg.categories
        self._language = cfg.language
        self._timeout = cfg.timeout
        self._max_pages = cfg.max_pages
        self._http: Optional[httpx.AsyncClient] = None

    async def __aenter__(self) -> "SearXNGClient":
        self._http = httpx.AsyncClient(
            timeout=self._timeout,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
                ),
                "Accept": "application/json",
            },
            follow_redirects=True,
        )
        return self

    async def __aexit__(self, *_) -> None:
        if self._http:
            await self._http.aclose()

    @retry(
        retry=retry_if_exception_type(httpx.TransportError),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        reraise=True,
    )
    async def _fetch_page(self, query: str, page: int) -> list[SearchResult]:
        """Fetch a single page of results from SearXNG."""
        params = {
            "q": query,
            "format": self._format,
            "categories": self._categories,
            "language": self._language,
            "pageno": page,
        }

        logger.info(
            "searxng.request",
            url=self._search_url,
            query=query,
            page=page,
        )

        resp = await self._http.get(self._search_url, params=params)

        # JSON format disabled → 403 Forbidden
        if resp.status_code == 403:
            raise SearXNGError(
                f"SearXNG instance at {self._search_url!r} returned 403 Forbidden "
                f"for format=json. Enable 'json' under the 'search.formats' key in "
                f"your SearXNG settings.yml, or set SCRAPER_SEARXNG_FORMAT=json."
            )

        if resp.status_code != 200:
            logger.warning(
                "searxng.bad_status",
                status=resp.status_code,
                url=self._search_url,
                query=query,
                page=page,
            )
            return []

        try:
            data = resp.json()
        except Exception as exc:
            # If instance returned HTML instead of JSON, it's a config problem
            if resp.headers.get("content-type", "").startswith("text/html"):
                raise SearXNGError(
                    f"SearXNG returned HTML instead of JSON. "
                    f"Ensure format=json is enabled in settings.yml. "
                    f"URL tried: {resp.url}"
                ) from exc
            raise

        raw_results = data.get("results", [])
        results = []
        for r in raw_results:
            try:
                results.append(
                    SearchResult(
                        url=r.get("url", ""),
                        title=r.get("title", ""),
                        content=r.get("content", ""),
                        engine=r.get("engine", ""),
                        category=r.get("category", ""),
                    )
                )
            except Exception:
                continue  # skip malformed entries

        logger.info(
            "searxng.page_results",
            query=query,
            page=page,
            count=len(results),
        )
        return results

    async def search(
        self,
        query: str,
        pages: Optional[int] = None,
    ) -> list[SearchResult]:
        """
        Search SearXNG for ``query``, fetching up to ``pages`` result pages.
        Returns deduplicated list of SearchResult objects.
        """
        max_pages = pages or self._max_pages
        seen_urls: set[str] = set()
        all_results: list[SearchResult] = []

        for page in range(1, max_pages + 1):
            try:
                page_results = await self._fetch_page(query, page)
            except SearXNGError:
                raise
            except Exception as exc:
                logger.error(
                    "searxng.fetch_error",
                    query=query,
                    page=page,
                    error=str(exc),
                )
                break

            if not page_results:
                break  # No more results

            for result in page_results:
                if result.url and result.url not in seen_urls:
                    seen_urls.add(result.url)
                    all_results.append(result)

            # Small polite delay between pages
            if page < max_pages:
                await asyncio.sleep(0.5)

        logger.info(
            "searxng.search_complete",
            query=query,
            total_results=len(all_results),
            pages_fetched=page,
        )
        return all_results

    async def search_for_domain(
        self,
        query: str,
        domain: str,
        pages: Optional[int] = None,
    ) -> list[SearchResult]:
        """
        Search with a site-restricted query variant.
        Returns results filtered to the target domain.
        """
        site_query = f"{query} site:{domain}"
        results = await self.search(site_query, pages=pages)
        # Secondary filter: ensure URL is actually from the domain
        return [r for r in results if domain in r.url]
