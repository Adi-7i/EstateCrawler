"""
Standalone JSONL exporter (used outside of pipeline for testing/debug).
"""
from __future__ import annotations

from pathlib import Path
from typing import Iterator, Union

import orjson

from scraper.utils.logging import get_logger

logger = get_logger(__name__)


def export_jsonl(
    items: list[dict],
    output_path: Union[str, Path],
) -> Path:
    """Write each item as one JSON line to the given path."""
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "wb") as fh:
        for item in items:
            fh.write(orjson.dumps(item, option=orjson.OPT_NON_STR_KEYS) + b"\n")

    logger.info("jsonl_exporter.written", path=str(path), count=len(items))
    return path


def stream_jsonl(
    items: Iterator[dict],
    output_path: Union[str, Path],
) -> int:
    """
    Stream items to JSONL, flushing after each write.
    Returns the total number of items written.
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0

    with open(path, "wb") as fh:
        for item in items:
            fh.write(orjson.dumps(item, option=orjson.OPT_NON_STR_KEYS) + b"\n")
            fh.flush()
            count += 1

    logger.info("jsonl_exporter.streamed", path=str(path), count=count)
    return count
