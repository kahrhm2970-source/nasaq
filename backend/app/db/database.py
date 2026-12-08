"""SQLite access, schema migration and synthetic-fixture import.

reset_demo_db() is DESTRUCTIVE and refuses any file whose name does not contain "demo".
Public-source records are imported separately (see public_import.py / seed.py)."""
from __future__ import annotations

import json
import logging
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from nasaq_contract import catalog

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")
DEFAULT_DB = os.environ.get("CULTURAMATCH_DB", "backend/demo_culturamatch.sqlite")
SCHEMA_VERSION = "2"
log = logging.getLogger(__name__)

# Columns added after schema v1; ALTER TABLE ADD COLUMN keeps existing rows.
_ADDED_COLUMNS = {
    "services": [("sector", "TEXT"), ("status", "TEXT NOT NULL DEFAULT 'approved'")],
    "projects": [("start_month", "TEXT"), ("user_delivery_preference", "TEXT"),
                 ("required_provider_type", "TEXT"), ("required_provider_type_quote", "TEXT"),
                 ("unmapped_requirements_json", "TEXT NOT NULL DEFAULT '[]'"), ("clarifying_question", "TEXT")],
    "providers": [("provider_type", "TEXT"), ("price_status", "TEXT"), ("availability_status", "TEXT"),
                  ("is_synthetic_demo", "INTEGER NOT NULL DEFAULT 1"),
                  ("source_kind", "TEXT NOT NULL DEFAULT 'synthetic_fixture'"),
                  ("source_url", "TEXT"), ("verification", "TEXT")],
    "projects_portfolio": [("scope_ar", "TEXT"), ("is_synthetic_demo", "INTEGER NOT NULL DEFAULT 1"),
                           ("source_url", "TEXT"), ("verification", "TEXT")],
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect(path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def session(path: str):
    conn = connect(path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def seed_catalog(conn: sqlite3.Connection) -> None:
    """Upsert the canonical catalog; keep legacy synthetic codes importable but flagged."""
    conn.executemany(
        "INSERT INTO services(code,label_ar,sector,status) VALUES (?,?,?,?) "
        "ON CONFLICT(code) DO UPDATE SET label_ar=excluded.label_ar, sector=excluded.sector, status=excluded.status",
        [(s["code"], s["name_ar"], s["sector"], s["status"]) for s in catalog.services()])
    conn.executemany(
        "INSERT INTO services(code,label_ar,sector,status) VALUES (?,?,NULL,'legacy_synthetic') "
        "ON CONFLICT(code) DO UPDATE SET status='legacy_synthetic'",
        list(catalog.legacy_synthetic_codes().items()))


def init_schema(conn: sqlite3.Connection) -> None:
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())
    seed_catalog(conn)
    conn.execute("INSERT OR REPLACE INTO schema_meta VALUES ('schema_version', ?)", (SCHEMA_VERSION,))


def _codes(codes) -> list:
    out = []
    for code in codes:
        code = catalog.canonical(code)
        if code not in out:
            out.append(code)
    return out


def import_fixtures(conn: sqlite3.Connection, data: dict) -> None:
    """Import the synthetic fixture; legacy alias codes are canonicalized here only."""
    now = utc_now()
    for p in data["projects"]:
        conn.execute(
            "INSERT INTO projects(id,description_ar,project_type,tags_type_project,city,budget_sar,"
            "deadline_days,start_in_days,mode_matching,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (p["id"], p["description_ar"], p["project_type"], json.dumps(p["tags_type_project"]),
             p["city"], p["budget_sar"], p["deadline_days"], p["start_in_days"], p["mode_matching"], now))
        conn.executemany(
            "INSERT INTO requirements_project(project_id,service_code,origin,state) VALUES (?,?,?,?)",
            [(p["id"], catalog.canonical(r["code"]), "explicit", r["state"]) for r in p["requirements"]])
    import_provider_directory(conn, data["providers"], data["portfolio"])


def import_provider_directory(conn: sqlite3.Connection, providers: list, portfolio: list) -> None:
    """Synthetic fixture providers: always flagged is_synthetic_demo=1 / synthetic_fixture."""
    types_by_provider = {}
    for e in portfolio:
        types_by_provider.setdefault(e["provider_id"], set()).add(e["project_type"])
    for p in providers:
        conn.execute(
            "INSERT INTO providers(id,name,city,model_delivery,price_min_sar,available_from_days,"
            "lead_time_days,tags_json,provider_type,is_synthetic_demo,source_kind) "
            "VALUES (?,?,?,?,?,?,?,?,?,1,'synthetic_fixture')",
            (p["id"], p["name"], p["city"], p["model_delivery"], p["price_min_sar"],
             p["available_from_days"], p["lead_time_days"], json.dumps(p["tags"]), p.get("provider_type")))
        conn.executemany("INSERT INTO services_provider VALUES (?,?)", [(p["id"], c) for c in _codes(p["services"])])
        conn.executemany("INSERT INTO areas_service_provider VALUES (?,?)",
                         [(p["id"], c) for c in p["cities_served"]])
        conn.executemany("INSERT INTO types_project_provider VALUES (?,?)",
                         [(p["id"], t) for t in sorted(types_by_provider.get(p["id"], []))])
    for e in portfolio:
        conn.execute("INSERT INTO projects_portfolio(id,provider_id,title,project_type,delivery,year,is_synthetic_demo) "
                     "VALUES (?,?,?,?,?,?,1)",
                     (e["id"], e["provider_id"], e["title"], e["project_type"], e["delivery"], e["year"]))
        conn.executemany("INSERT INTO services_portfolio VALUES (?,?)", [(e["id"], c) for c in _codes(e["services"])])


def reset_demo_db(path: str, fixtures_path: str = None, include_synthetic: bool = True) -> None:
    if "demo" not in os.path.basename(path):
        raise ValueError("refusing to reset a database whose file name does not contain 'demo'")
    if fixtures_path is None:
        from matching.repository import DEFAULT_FIXTURES
        fixtures_path = DEFAULT_FIXTURES
    with open(fixtures_path, encoding="utf-8") as f:
        data = json.load(f)
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if os.path.exists(path):
        os.remove(path)
    with session(path) as conn:
        init_schema(conn)
        if include_synthetic:
            import_fixtures(conn, data)


def add_showcase_data(conn: sqlite3.Connection) -> None:
    from matching.repository import DEFAULT_FIXTURES

    path = Path(DEFAULT_FIXTURES).with_name("showcase_data.json")
    data = json.loads(path.read_text(encoding="utf-8"))
    existing_ids = {row["id"] for row in conn.execute("SELECT id FROM providers")}
    providers = [row for row in data["providers"] if row["id"] not in existing_ids]
    if not providers:
        return
    ids = {row["id"] for row in providers}
    portfolio = [row for row in data["portfolio"] if row["provider_id"] in ids]
    import_provider_directory(conn, providers, portfolio)


def _columns(conn, table: str) -> set:
    return {row["name"] for row in conn.execute(f"PRAGMA table_info({table})")}


def _canonicalize_legacy_codes(conn: sqlite3.Connection) -> list:
    """Move rows that use legacy alias codes to the canonical code (explicit, logged migration)."""
    moved = []
    for old, new in catalog.legacy_aliases().items():
        if not conn.execute("SELECT 1 FROM services WHERE code=?", (old,)).fetchone():
            continue
        for table in ("services_provider", "services_portfolio", "requirements_project"):
            conn.execute(f"UPDATE OR IGNORE {table} SET service_code=? WHERE service_code=?", (new, old))
            conn.execute(f"DELETE FROM {table} WHERE service_code=?", (old,))
        conn.execute("UPDATE results_matching SET target_service_code=? WHERE target_service_code=?", (new, old))
        conn.execute("DELETE FROM services WHERE code=?", (old,))
        moved.append(f"{old}->{new}")
    return moved


def migrate(conn: sqlite3.Connection) -> list:
    """Idempotent upgrade of an existing database to schema v2. Returns the steps applied."""
    steps = []
    conn.execute("CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    for table, columns in _ADDED_COLUMNS.items():
        present = _columns(conn, table)
        for name, ddl in columns:
            if name not in present:
                conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {ddl}")
                steps.append(f"add {table}.{name}")
    if "evidence_quote" not in _columns(conn, "requirements_project"):
        # Rebuild to pick up evidence_quote and the full requirement-state CHECK.
        schema = Path(SCHEMA_PATH).read_text(encoding="utf-8")
        start = schema.index("CREATE TABLE requirements_project (")
        end = schema.index("\n);", start) + 3
        conn.execute("ALTER TABLE requirements_project RENAME TO requirements_project_legacy")
        conn.execute(schema[start:end])
        conn.execute("INSERT INTO requirements_project(project_id,service_code,origin,state,note) "
                     "SELECT project_id,service_code,origin,state,note FROM requirements_project_legacy ORDER BY rowid")
        conn.execute("DROP TABLE requirements_project_legacy")
        steps.append("rebuild requirements_project")
    seed_catalog(conn)
    steps += [f"canonicalize {m}" for m in _canonicalize_legacy_codes(conn)]
    known = set(catalog.labels()) | set(catalog.legacy_synthetic_codes())
    stray = [row["code"] for row in conn.execute("SELECT code FROM services") if row["code"] not in known]
    if stray:
        conn.executemany("UPDATE services SET status='legacy_synthetic' WHERE code=?", [(c,) for c in stray])
        steps.append(f"flag non-catalog codes {sorted(stray)}")
    conn.execute("INSERT OR REPLACE INTO schema_meta VALUES ('schema_version', ?)", (SCHEMA_VERSION,))
    if steps:
        log.info("database migrated: %s", "; ".join(steps))
    return steps


def ensure_demo_db(path: str) -> None:
    """Create the demo database if missing; otherwise migrate it in place (additive only)."""
    if not os.path.exists(path):
        reset_demo_db(path)
    with session(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        migrate(conn)
        if "demo" in os.path.basename(path):
            add_showcase_data(conn)


if __name__ == "__main__":
    reset_demo_db(DEFAULT_DB)
    print(f"demo database rebuilt: {DEFAULT_DB}")
