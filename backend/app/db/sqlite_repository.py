"""Repository backed by SQLite (same interface as matching.repository.InMemoryRepository).
A short-lived connection per call: tools may run in worker threads (SQLite objects are per-thread)."""
from __future__ import annotations

import json
from contextlib import closing

from .database import connect


class SqliteRepository:
    def __init__(self, path: str):
        self.path = path

    def _rows(self, sql: str, args=()) -> list:
        with closing(connect(self.path)) as conn:
            return [dict(r) for r in conn.execute(sql, args)]

    def get_project(self, project_id: str) -> dict:
        rows = self._rows("SELECT * FROM projects WHERE id=?", (project_id,))
        if not rows:
            raise KeyError(f"unknown project_id: {project_id}")
        p = rows[0]
        p["tags_type_project"] = json.loads(p["tags_type_project"])
        p["unmapped_requirements"] = json.loads(p.pop("unmapped_requirements_json", None) or "[]")
        p.setdefault("required_provider_type", None)
        p.setdefault("required_provider_type_quote", None)
        p.setdefault("clarifying_question", None)
        p["requirements"] = [
            {"code": r["service_code"], "state": r["state"], "origin": r["origin"], "note": r["note"],
             "evidence_quote": r["evidence_quote"]}
            for r in self._rows("SELECT * FROM requirements_project WHERE project_id=? ORDER BY rowid",
                                (project_id,))]
        return p

    def _provider(self, row: dict) -> dict:
        pid = row["id"]
        row["tags"] = json.loads(row.pop("tags_json"))
        row["services"] = [r["service_code"] for r in self._rows(
            "SELECT service_code FROM services_provider WHERE provider_id=? ORDER BY rowid", (pid,))]
        row["cities_served"] = [r["city"] for r in self._rows(
            "SELECT city FROM areas_service_provider WHERE provider_id=? ORDER BY rowid", (pid,))]
        return row

    def list_providers(self) -> list:
        return [self._provider(r) for r in self._rows("SELECT * FROM providers ORDER BY id")]

    def get_provider(self, provider_id: str) -> dict:
        rows = self._rows("SELECT * FROM providers WHERE id=?", (provider_id,))
        if not rows:
            raise KeyError(f"unknown provider_id: {provider_id}")
        return self._provider(rows[0])

    def portfolio_for(self, provider_id: str) -> list:
        """Only entries owned by this provider."""
        out = []
        for e in self._rows("SELECT * FROM projects_portfolio WHERE provider_id=? ORDER BY rowid", (provider_id,)):
            e["services"] = [r["service_code"] for r in self._rows(
                "SELECT service_code FROM services_portfolio WHERE portfolio_id=? ORDER BY rowid", (e["id"],))]
            out.append(e)
        return out

    def catalog_codes(self) -> list:
        return [r["code"] for r in self._rows("SELECT code FROM services ORDER BY rowid")]

    def validate(self) -> list:
        with closing(connect(self.path)) as conn:
            return [f"FK violation in {r[0]} (rowid {r[1]}) -> {r[2]}"
                    for r in conn.execute("PRAGMA foreign_key_check")]
