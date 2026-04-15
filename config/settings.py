"""
Configuration system for property-scraper.
Reads from config/defaults.yaml, then merges environment variables (SCRAPER_ prefix).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Literal

import yaml
from pydantic import AnyHttpUrl, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


_CONFIG_DIR = Path(__file__).parent
_DEFAULTS_FILE = _CONFIG_DIR / "defaults.yaml"


def _load_yaml_defaults() -> dict:
    if _DEFAULTS_FILE.exists():
        with open(_DEFAULTS_FILE, "r") as f:
            return yaml.safe_load(f) or {}
    return {}


_YAML = _load_yaml_defaults()


class SearXNGConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCRAPER_SEARXNG_", extra="ignore")

    base_url: str = Field(
        default=_YAML.get("searxng", {}).get("base_url", "https://searxng.cynerza.in")
    )
    search_path: str = Field(
        default=_YAML.get("searxng", {}).get("search_path", "/search")
    )
    format: Literal["json"] = Field(
        default=_YAML.get("searxng", {}).get("format", "json"),
        description="Must be 'json'. If the instance disallows it, a RuntimeError is raised.",
    )
    max_pages: int = Field(default=_YAML.get("searxng", {}).get("max_pages", 3))
    categories: str = Field(default=_YAML.get("searxng", {}).get("categories", "general"))
    language: str = Field(default=_YAML.get("searxng", {}).get("language", "en"))
    timeout: int = Field(default=_YAML.get("searxng", {}).get("timeout", 15))
    retry_attempts: int = Field(default=_YAML.get("searxng", {}).get("retry_attempts", 3))
    retry_wait_seconds: int = Field(
        default=_YAML.get("searxng", {}).get("retry_wait_seconds", 2)
    )

    @property
    def search_url(self) -> str:
        return self.base_url.rstrip("/") + self.search_path


class ScrapingConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCRAPER_SCRAPING_", extra="ignore")

    allowed_domains: list[str] = Field(
        default=_YAML.get("scraping", {}).get(
            "allowed_domains", ["magicbricks.com", "99acres.com"]
        )
    )
    max_results_per_query: int = Field(
        default=_YAML.get("scraping", {}).get("max_results_per_query", 30)
    )
    min_score_threshold: int = Field(
        default=_YAML.get("scraping", {}).get("min_score_threshold", 5)
    )
    download_delay: float = Field(
        default=_YAML.get("scraping", {}).get("download_delay", 2.5)
    )
    concurrent_requests: int = Field(
        default=_YAML.get("scraping", {}).get("concurrent_requests", 4)
    )
    autothrottle_enabled: bool = Field(
        default=_YAML.get("scraping", {}).get("autothrottle_enabled", True)
    )
    autothrottle_target_concurrency: float = Field(
        default=_YAML.get("scraping", {}).get("autothrottle_target_concurrency", 3.0)
    )
    playwright_headless: bool = Field(
        default=_YAML.get("scraping", {}).get("playwright_headless", True)
    )
    navigation_timeout: int = Field(
        default=_YAML.get("scraping", {}).get("navigation_timeout", 45000)
    )
    page_load_wait: str = Field(
        default=_YAML.get("scraping", {}).get("page_load_wait", "networkidle")
    )
    use_playwright_for: list[str] = Field(
        default=_YAML.get("scraping", {}).get(
            "use_playwright_for", ["magicbricks.com", "99acres.com"]
        )
    )
    capture_xhr_for: list[str] = Field(
        default=_YAML.get("scraping", {}).get(
            "capture_xhr_for", ["magicbricks.com", "99acres.com"]
        )
    )


class ExportConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCRAPER_EXPORT_", extra="ignore")

    output_dir: str = Field(
        default=_YAML.get("export", {}).get("output_dir", "./output")
    )
    formats: list[str] = Field(
        default=_YAML.get("export", {}).get("formats", ["json", "jsonl"])
    )
    save_raw_html: bool = Field(
        default=_YAML.get("export", {}).get("save_raw_html", False)
    )
    raw_html_dir: str = Field(
        default=_YAML.get("export", {}).get("raw_html_dir", "./output/raw_html")
    )


class LoggingConfig(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="SCRAPER_LOGGING_", extra="ignore")

    level: str = Field(default=_YAML.get("logging", {}).get("level", "INFO"))
    format: Literal["console", "json"] = Field(
        default=_YAML.get("logging", {}).get("format", "console")
    )
    log_dir: str = Field(default=_YAML.get("logging", {}).get("log_dir", "./logs"))
    failed_urls_log: str = Field(
        default=_YAML.get("logging", {}).get("failed_urls_log", "./logs/failed_urls.log")
    )


class AppConfig(BaseSettings):
    """Root configuration object. Instantiate once and pass around."""

    model_config = SettingsConfigDict(extra="ignore")

    searxng: SearXNGConfig = Field(default_factory=SearXNGConfig)
    scraping: ScrapingConfig = Field(default_factory=ScrapingConfig)
    export: ExportConfig = Field(default_factory=ExportConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)


# Module-level singleton — import this from anywhere
_config: AppConfig | None = None


def get_config() -> AppConfig:
    global _config
    if _config is None:
        _config = AppConfig()
    return _config


def reset_config() -> None:
    """Force re-read config (useful in tests)."""
    global _config
    _config = None
