"""
Standalone JSON array exporter (used outside of pipeline for testing/debug).
The ExportPipeline in pipelines.py handles in-flow export during crawls.
"""
from __future__ import annotations

from pathlib import Path
from typing import Union

import orjson

from scraper.utils.logging import get_logger

logger = get_logger(__name__)


def export_json(
    items: list[dict],
    output_path: Union[str, Path],
    pretty: bool = True,
) -> Path:
    """
    Write a list of property dicts as a JSON array to the given path.

    Args:
        items:        List of serialisable dicts.
        output_path:  Target file path (created if missing).
        pretty:       If True, indent with 2 spaces.

    Returns:
        Resolved output path.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    options = orjson.OPT_NON_STR_KEYS
    if pretty:
        options |= orjson.OPT_INDENT_2

    path.write_bytes(orjson.dumps(items, option=options))
    logger.info("json_exporter.written", path=str(path), count=len(items))
    return path
