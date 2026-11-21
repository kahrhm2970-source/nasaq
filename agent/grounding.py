"""Resolve requirement evidence to text supplied by the project owner."""
from __future__ import annotations

import re


def source_segments(description: str) -> list[str]:
    parts = re.split(r"(?<=[.!?؟؛،])\s+|\n+", description)
    return [part.strip() for part in parts if part.strip()]


def requirement_excerpt(description: str, segments: list[str], row: dict) -> str | None:
    quote = row.get("evidence_quote")
    if isinstance(quote, str) and quote.strip() and quote.strip() in description:
        return quote.strip()
    segment = row.get("evidence_segment")
    if type(segment) is int and 0 <= segment < len(segments):
        return segments[segment]
    return None
