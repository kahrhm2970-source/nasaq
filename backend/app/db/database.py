"""SQLite access + demo import.

reset_demo_db() is DESTRUCTIVE and refuses any file whose name does not contain "demo"."""
from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")
DEFAULT_DB = os.environ.get("CULTURAMATCH_DB", "backend/demo_culturamatch.sqlite")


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


def init_schema(conn: sqlite3.Connection) -> None:
    with open(SCHEMA_PATH, encoding="utf-8") as f:
        conn.executescript(f.read())


def import_fixtures(conn: sqlite3.Connection, data: dict) -> None:
    now = utc_now()
    conn.executemany("INSERT INTO services(code, label_ar) VALUES (?,?)",
                     [(s["code"], s["label_ar"]) for s in data["catalog"]])
    for p in data["projects"]:
        conn.execute(
            "INSERT INTO projects(id,description_ar,project_type,tags_type_project,city,budget_sar,"
            "deadline_days,start_in_days,mode_matching,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
            (p["id"], p["description_ar"], p["project_type"], json.dumps(p["tags_type_project"]),
             p["city"], p["budget_sar"], p["deadline_days"], p["start_in_days"], p["mode_matching"], now))
        conn.executemany(
            "INSERT INTO requirements_project(project_id,service_code,origin,state) VALUES (?,?,?,?)",
            [(p["id"], r["code"], "explicit", r["state"]) for r in p["requirements"]])
    import_provider_directory(conn, data["providers"], data["portfolio"])


def import_provider_directory(conn: sqlite3.Connection, providers: list, portfolio: list) -> None:
    types_by_provider = {}
    for e in portfolio:
        types_by_provider.setdefault(e["provider_id"], set()).add(e["project_type"])
    for p in providers:
        conn.execute(
            "INSERT INTO providers(id,name,city,model_delivery,price_min_sar,available_from_days,"
            "lead_time_days,tags_json) VALUES (?,?,?,?,?,?,?,?)",
            (p["id"], p["name"], p["city"], p["model_delivery"], p["price_min_sar"],
             p["available_from_days"], p["lead_time_days"], json.dumps(p["tags"])))
        conn.executemany("INSERT INTO services_provider VALUES (?,?)", [(p["id"], c) for c in p["services"]])
        conn.executemany("INSERT INTO areas_service_provider VALUES (?,?)",
                         [(p["id"], c) for c in p["cities_served"]])
        conn.executemany("INSERT INTO types_project_provider VALUES (?,?)",
                         [(p["id"], t) for t in sorted(types_by_provider.get(p["id"], []))])
    for e in portfolio:
        conn.execute("INSERT INTO projects_portfolio(id,provider_id,title,project_type,delivery,year) "
                     "VALUES (?,?,?,?,?,?)",
                     (e["id"], e["provider_id"], e["title"], e["project_type"], e["delivery"], e["year"]))
        conn.executemany("INSERT INTO services_portfolio VALUES (?,?)", [(e["id"], c) for c in e["services"]])


def reset_demo_db(path: str, fixtures_path: str = None) -> None:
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
    conn.executemany("INSERT INTO services(code, label_ar) VALUES (?,?) ON CONFLICT(code) DO NOTHING",
                     [(row["code"], row["label_ar"]) for row in data["catalog"]])
    import_provider_directory(conn, providers, portfolio)


def ensure_demo_db(path: str) -> None:
    if not os.path.exists(path):
        reset_demo_db(path)
    with session(path) as conn:
        conn.execute("BEGIN IMMEDIATE")
        fields = {row["name"] for row in conn.execute("PRAGMA table_info(projects)")}
        if "start_month" not in fields:
            conn.execute("ALTER TABLE projects ADD COLUMN start_month TEXT")
        requirement_fields = {row["name"] for row in conn.execute("PRAGMA table_info(requirements_project)")}
        if "evidence_quote" not in requirement_fields:
            schema = Path(SCHEMA_PATH).read_text(encoding="utf-8")
            table = "CREATE TABLE requirements_project ("
            start = schema.index(table)
            end = schema.index("\n);", start) + 3
            conn.execute("ALTER TABLE requirements_project RENAME TO requirements_project_legacy")
            conn.execute(schema[start:end])
            conn.execute("INSERT INTO requirements_project(project_id,service_code,origin,state,note) "
                         "SELECT project_id,service_code,origin,state,note FROM requirements_project_legacy ORDER BY rowid")
            conn.execute("DROP TABLE requirements_project_legacy")
        if "demo" in os.path.basename(path):
            add_showcase_data(conn)


if __name__ == "__main__":
    reset_demo_db(DEFAULT_DB)
    print(f"demo database rebuilt: {DEFAULT_DB}")
