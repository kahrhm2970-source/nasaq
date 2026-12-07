"""Single source of truth for service codes (data/catalog/services.json).

The agent, the matching engine, the SQLite seed and the API all read this module.
Legacy codes from the old synthetic fixture are resolved here and nowhere else.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

CATALOG_PATH = Path(__file__).resolve().parents[1] / "data" / "catalog" / "services.json"
SERVICE_STATUSES = frozenset({"approved", "proposed_extension"})


@lru_cache(maxsize=1)
def _load() -> dict:
    data = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    codes = [row["code"] for row in data["services"]]
    if len(codes) != len(set(codes)):
        raise ValueError("duplicate service code in catalog")
    for row in data["services"]:
        if row.get("status") not in SERVICE_STATUSES:
            raise ValueError(f"invalid status for {row['code']}")
    for old, new in data["legacy_aliases"].items():
        if new not in codes or old in codes:
            raise ValueError(f"invalid legacy alias {old} -> {new}")
    return data


def services() -> list[dict]:
    """All matchable services (approved + proposed extensions), in catalog order."""
    return [dict(row) for row in _load()["services"]]


def labels() -> dict[str, str]:
    """code -> Arabic label for every matchable service."""
    return {row["code"]: row["name_ar"] for row in _load()["services"]}


def legacy_aliases() -> dict[str, str]:
    return dict(_load()["legacy_aliases"])


def legacy_synthetic_codes() -> dict[str, str]:
    """Broad codes kept only so the old synthetic fixture stays importable.
    They are never offered to the agent."""
    return dict(_load()["legacy_synthetic_codes"])


def canonical(code: str) -> str:
    return _load()["legacy_aliases"].get(code, code)


def version() -> str:
    return _load()["catalog_version"]
