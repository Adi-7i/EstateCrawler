"""
CLI entry point for property-scraper.

Usage:
    python -m scraper "3 bhk flat noida sector 62"
    scraper "3 bhk flat noida sector 62" --domains magicbricks.com,99acres.com
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scraper",
        description="Property scraper — SearXNG discovery + Playwright extraction",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  scraper "3 bhk flat noida sector 62"
  scraper "2 bhk apartment gurgaon under 80 lakh" --max-results 15
  scraper "plot for sale pune" --domains 99acres.com --log-level DEBUG
  scraper "villa bangalore" --output-dir ./my_output --no-jsonl
        """,
    )
    p.add_argument("query", help="Natural-language property search query")
    p.add_argument(
        "--domains",
        default=None,
        help="Comma-separated allowed domains (default: magicbricks.com,99acres.com)",
    )
    p.add_argument(
        "--max-results",
        type=int,
        default=None,
        help="Max property URLs to scrape (default from config)",
    )
    p.add_argument(
        "--output-dir",
        default=None,
        help="Output directory for results.json / results.jsonl (default: ./output/<run_id>)",
    )
    p.add_argument(
        "--log-level",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default=None,
        help="Log verbosity level (default: INFO)",
    )
    p.add_argument(
        "--log-format",
        choices=["console", "json"],
        default=None,
        help="Log format: console (coloured) or json (machine-readable)",
    )
    p.add_argument(
        "--headless",
        action="store_true",
        default=None,
        help="Force headless browser mode",
    )
    p.add_argument(
        "--no-jsonl",
        action="store_true",
        help="Skip JSONL output (write only JSON)",
    )
    p.add_argument(
        "--save-html",
        action="store_true",
        help="Save raw HTML of each scraped page for debugging",
    )
    p.add_argument(
        "--searxng-url",
        default=None,
        help="Override SearXNG base URL (e.g. https://searxng.cynerza.in)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    # Apply CLI overrides to environment before loading config
    import os
    if args.log_level:
        os.environ["SCRAPER_LOGGING_LEVEL"] = args.log_level
    if args.log_format:
        os.environ["SCRAPER_LOGGING_FORMAT"] = args.log_format
    if args.headless:
        os.environ["SCRAPER_SCRAPING_PLAYWRIGHT_HEADLESS"] = "true"
    if args.searxng_url:
        os.environ["SCRAPER_SEARXNG_BASE_URL"] = args.searxng_url
    if args.save_html:
        os.environ["SCRAPER_EXPORT_SAVE_RAW_HTML"] = "true"

    # Reset singleton so env overrides apply
    from config.settings import reset_config
    reset_config()

    from config.settings import get_config
    cfg = get_config()

    # Apply format override
    if args.no_jsonl and "jsonl" in cfg.export.formats:
        cfg.export.formats = [f for f in cfg.export.formats if f != "jsonl"]

    # Parse domains
    domains = None
    if args.domains:
        domains = [d.strip() for d in args.domains.split(",") if d.strip()]

    # Banner
    print(
        "\n"
        "╔══════════════════════════════════════════╗\n"
        "║      Property Scraper  v0.1.0            ║\n"
        "║  SearXNG + Scrapy + Playwright           ║\n"
        "╚══════════════════════════════════════════╝"
    )
    print(f"\n📋  Query     : {args.query}")
    print(f"🌐  SearXNG   : {cfg.searxng.base_url}")
    print(f"🏠  Domains   : {', '.join(domains or cfg.scraping.allowed_domains)}")

    # Run
    from scraper.runner import Runner
    try:
        runner = Runner(cfg)
        out_dir = runner.run(
            query=args.query,
            domains=domains,
            max_results=args.max_results,
            output_dir=args.output_dir,
        )
        print(f"\n📁  Results   : {out_dir}/results.json")
        return 0

    except KeyboardInterrupt:
        print("\n\n⚠  Interrupted by user.")
        return 130

    except Exception as exc:
        print(f"\n❌  Error: {exc}", file=sys.stderr)
        if args.log_level == "DEBUG":
            import traceback
            traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
