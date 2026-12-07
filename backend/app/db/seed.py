"""One documented seed/validate command.

  python -m backend.app.db.seed --reset --dataset all        # rebuild demo DB: synthetic + public sources
  python -m backend.app.db.seed --dataset public             # (re)import public sources into existing DB
  python -m backend.app.db.seed --validate-only              # check the bundle and DB integrity, write nothing

--reset only works on files whose name contains "demo". Re-running never duplicates records.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from .database import DEFAULT_DB, add_showcase_data, ensure_demo_db, reset_demo_db, session
from .public_import import DEFAULT_BUNDLE, import_bundle, load_bundle, validate_bundle
from .sqlite_repository import SqliteRepository


def summary(path: str) -> dict:
    with session(path) as conn:
        by_source = {row["source_kind"]: row["n"] for row in conn.execute(
            "SELECT source_kind, COUNT(*) AS n FROM providers GROUP BY source_kind")}
        portfolios = {("synthetic" if row["is_synthetic_demo"] else "public_source"): row["n"] for row in conn.execute(
            "SELECT is_synthetic_demo, COUNT(*) AS n FROM projects_portfolio GROUP BY is_synthetic_demo")}
        services = {row["status"]: row["n"] for row in conn.execute(
            "SELECT status, COUNT(*) AS n FROM services GROUP BY status")}
    return {"db": path, "providers": by_source, "portfolios": portfolios, "services": services,
            "integrity_errors": SqliteRepository(path).validate()}


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=DEFAULT_DB)
    parser.add_argument("--dataset", choices=("synthetic", "public", "all"), default="all")
    parser.add_argument("--bundle", default=str(DEFAULT_BUNDLE))
    parser.add_argument("--reset", action="store_true", help="delete and rebuild a *demo* database")
    parser.add_argument("--validate-only", action="store_true")
    args = parser.parse_args(argv)

    bundle = load_bundle(args.bundle) if args.dataset in ("public", "all") else None
    errors = validate_bundle(bundle) if bundle else []
    if args.validate_only:
        report = {"bundle_errors": errors}
        if os.path.exists(args.db):
            report["database"] = summary(args.db)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 1 if errors or report.get("database", {}).get("integrity_errors") else 0
    if errors:
        print(json.dumps({"bundle_errors": errors}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1

    if args.reset:
        reset_demo_db(args.db, include_synthetic=args.dataset in ("synthetic", "all"))
        if args.dataset in ("synthetic", "all"):
            with session(args.db) as conn:
                add_showcase_data(conn)
    else:
        ensure_demo_db(args.db)
    if bundle:
        with session(args.db) as conn:
            import_bundle(conn, bundle)
    report = summary(args.db)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 1 if report["integrity_errors"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
