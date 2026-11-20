"""Data access. The engine only talks to the `Repository` interface, so the
SQLite/shared-data source can be plugged in without touching the other modules.

NOTE: field names follow the demo fixtures (fixtures/demo_data.json). Adapt
`from_json` (or add a SqliteRepository) once the shared schema is confirmed."""
from __future__ import annotations

import json
import os
from typing import Optional

DEFAULT_FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures", "demo_data.json")


def active_service_codes(project: dict) -> list:
    """Only confirmed services are active; completed/proposed are never searched."""
    return [r["code"] for r in project.get("requirements", []) if r.get("state") == "confirmed"]


class InMemoryRepository:
    def __init__(self, data: dict):
        self.data = data
        self._providers = {p["id"]: p for p in data["providers"]}
        self._projects = {p["id"]: p for p in data["projects"]}

    @classmethod
    def from_json(cls, path: Optional[str] = None) -> "InMemoryRepository":
        with open(path or DEFAULT_FIXTURES, encoding="utf-8") as f:
            return cls(json.load(f))

    def get_project(self, project_id: str) -> dict:
        if project_id not in self._projects:
            raise KeyError(f"unknown project_id: {project_id}")
        return self._projects[project_id]

    def list_providers(self) -> list:
        return sorted(self._providers.values(), key=lambda p: p["id"])

    def get_provider(self, provider_id: str) -> dict:
        if provider_id not in self._providers:
            raise KeyError(f"unknown provider_id: {provider_id}")
        return self._providers[provider_id]

    def portfolio_for(self, provider_id: str) -> list:
        """Only entries OWNED by this provider (never another provider's)."""
        return [e for e in self.data["portfolio"] if e["provider_id"] == provider_id]

    def catalog_codes(self) -> list:
        return [s["code"] for s in self.data["catalog"]]

    def validate(self) -> list:
        """Referential integrity errors (empty list == OK)."""
        errs, codes = [], set(self.catalog_codes())
        for e in self.data["portfolio"]:
            if e["provider_id"] not in self._providers:
                errs.append(f"{e['id']}: unknown provider {e['provider_id']}")
            for c in e["services"]:
                if c not in codes:
                    errs.append(f"{e['id']}: unknown service code {c}")
        for p in self.data["providers"]:
            for c in p["services"]:
                if c not in codes:
                    errs.append(f"{p['id']}: unknown service code {c}")
        for pr in self.data["projects"]:
            for r in pr["requirements"]:
                if r["code"] not in codes:
                    errs.append(f"{pr['id']}: unknown service code {r['code']}")
        return errs
