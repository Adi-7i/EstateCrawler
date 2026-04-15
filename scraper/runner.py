"""
End-to-end orchestrator.

Ties together:
  1. SearXNG discovery
  2. URL filtering and ranking
  3. Scrapy + Playwright crawl
  4. JSON + JSONL export
"""
from __future__ import annotations

import asyncio
import os
import sys
import time
from pathlib import Path
from typing import Optional

from scrapy.crawler import CrawlerProcess
from scrapy.utils.project import get_project_settings

from config.settings import get_config, AppConfig
from scraper.discovery.client import SearXNGClient
from scraper.discovery.query_builder import build_queries
from scraper.discovery.url_filter import filter_and_rank
from scraper.models.search_result import SearchResult
from scraper.utils.logging import get_logger, setup_logging

logger = get_logger(__name__)


class Runner:
    """
    Top-level orchestrator. Create once and call .run().
    """

    def __init__(self, config: Optional[AppConfig] = None) -> None:
        self._cfg = config or get_config()
        setup_logging(
            level=self._cfg.logging.level,
            fmt=self._cfg.logging.format,
            log_dir=self._cfg.logging.log_dir,
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def run(
        self,
        query: str,
        domains: Optional[list[str]] = None,
        max_results: Optional[int] = None,
        output_dir: Optional[str] = None,
        run_id: Optional[str] = None,
    ) -> Path:
        """
        Execute one full scrape for the given query.

        Args:
            query:      Natural-language property search query.
            domains:    Override allowed domains (default from config).
            max_results: Override max URLs to scrape.
            output_dir: Override output directory.
            run_id:     Unique identifier for this run (used in filenames).

        Returns:
            Path to the output directory containing results.json / results.jsonl.
        """
        start = time.time()
        run_id = run_id or f"run_{int(start)}"
        domains = domains or self._cfg.scraping.allowed_domains
        max_results = max_results or self._cfg.scraping.max_results_per_query
        out_dir = Path(output_dir or self._cfg.export.output_dir) / run_id
        out_dir.mkdir(parents=True, exist_ok=True)

        logger.info(
            "runner.start",
            query=query,
            domains=domains,
            max_results=max_results,
            output_dir=str(out_dir),
        )

        # Stage 1 + 2: Discovery
        results = self._discover(query, domains)

        if not results:
            logger.warning("runner.no_discovery_results", query=query)
            print(f"\n⚠  No results found from SearXNG for: {query!r}")
            print("   Check that your SearXNG instance is reachable and format=json is enabled.")
            return out_dir

        # Stage 3: Filter + rank
        ranked = filter_and_rank(
            results=results,
            user_query=query,
            allowed_domains=domains,
            min_score=self._cfg.scraping.min_score_threshold,
            max_results=max_results,
        )

        if not ranked:
            logger.warning("runner.all_urls_filtered_out", query=query)
            print(f"\n⚠  All {len(results)} discovered URLs were filtered out (low relevance score).")
            return out_dir

        logger.info("runner.urls_to_crawl", count=len(ranked))
        print(f"\n🔍  Discovered {len(results)} URLs → {len(ranked)} passed filter")

        # Stage 4-8: Crawl + extract + export
        target_urls = [
            {"url": r.url, "search_result": r.to_dict()}
            for r in ranked
        ]
        self._crawl(target_urls, query, run_id, out_dir)

        elapsed = time.time() - start
        logger.info("runner.complete", elapsed_seconds=round(elapsed, 1), output_dir=str(out_dir))
        print(f"\n✅  Done in {elapsed:.1f}s — output: {out_dir}")
        return out_dir

    # ------------------------------------------------------------------
    # Internal stages
    # ------------------------------------------------------------------

    def _discover(
        self,
        query: str,
        domains: list[str],
    ) -> list[SearchResult]:
        """Run SearXNG discovery across all query variants."""
        query_variants = build_queries(query, domains, expand=True)
        logger.info("runner.discovery_variants", count=len(query_variants))

        all_results: list[SearchResult] = []
        seen_urls: set[str] = set()

        async def _run_all():
            async with SearXNGClient() as client:
                for variant in query_variants:
                    q = variant["query"]
                    domain = variant.get("domain")
                    try:
                        if domain:
                            page_results = await client.search_for_domain(q, domain)
                        else:
                            page_results = await client.search(q)
                        for r in page_results:
                            if r.url and r.url not in seen_urls:
                                seen_urls.add(r.url)
                                all_results.append(r)
                    except Exception as exc:
                        logger.error(
                            "runner.discovery_error",
                            query=q,
                            error=str(exc),
                        )
                        if "SearXNGError" in type(exc).__name__:
                            # Config-level error — re-raise so CLI can show clear message
                            raise

        asyncio.run(_run_all())
        return all_results

    def _crawl(
        self,
        target_urls: list[dict],
        query: str,
        run_id: str,
        out_dir: Path,
    ) -> None:
        """Launch the Scrapy CrawlerProcess for the given URL list."""
        # Override export output dir for this run
        os.environ["SCRAPER_EXPORT_OUTPUT_DIR"] = str(out_dir)

        from scraper.crawl.spiders.property_spider import PropertySpider

        # Build Scrapy settings from our settings module
        settings = get_project_settings()
        settings.setmodule("scraper.crawl.settings")
        settings.set("SCRAPY_SETTINGS_MODULE", "scraper.crawl.settings")

        process = CrawlerProcess(settings)
        process.crawl(
            PropertySpider,
            target_urls=target_urls,
            query=query,
            run_id=run_id,
        )
        process.start()  # blocks until crawl is complete
