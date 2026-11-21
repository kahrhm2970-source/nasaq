"""Show narrow and portfolio-aware SQLite search evidence."""
from __future__ import annotations

import argparse
import json
import os
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from backend.app.db.database import DEFAULT_DB, reset_demo_db

from .sqlite_tools import MatchingTools, ReadOnlyRepository


@contextmanager
def demo_database(path: str | None = None):
    if path or os.getenv("CULTURAMATCH_DB") or Path(DEFAULT_DB).is_file():
        yield path or os.getenv("CULTURAMATCH_DB") or DEFAULT_DB
        return
    with TemporaryDirectory(prefix="nasaq-matching-") as directory:
        fixture_db = str(Path(directory) / "demo.sqlite")
        reset_demo_db(fixture_db)
        yield fixture_db


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db")
    parser.add_argument("--project-id", default="P-DOC-001")
    args = parser.parse_args()
    with demo_database(args.db) as path:
        project = ReadOnlyRepository(path).get_project(args.project_id)
        tools = MatchingTools(path)
        for mode in ("tag_only", "portfolio_and_capabilities"):
            candidates = tools.search_providers(project, mode)
            print(json.dumps({"search_mode": mode, "candidates": candidates}, ensure_ascii=True))
        ranked = tools.rank_candidates(project, [row["provider_id"] for row in candidates])
        print(json.dumps({"ranked": ranked}, ensure_ascii=True))


if __name__ == "__main__":
    main()
