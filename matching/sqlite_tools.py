"""Read-only matching against the team's SQLite tables."""
from __future__ import annotations

import os
import sqlite3
from contextlib import closing
from pathlib import Path
from typing import Literal

from backend.app.db.sqlite_repository import SqliteRepository

from . import tools
from .filtering import check_constraints, has_failed
from .ranking import POLICIES

SearchMode = Literal["tag_only", "portfolio_and_capabilities"]
MatchingMode = Literal["project_level", "service_level"]
ENGINE_MODES = {"project_level": "level_project", "service_level": "level_service"}

# The older demo fixture uses these names for the same individual services.
# Its broad production code does not establish cinematography or sound.
ALIASES = {
    "editing.film": "film.editing",
    "scriptwriting.film": "film.scriptwriting",
    "exhibition.design": "exhibition.spatial_design",
}


class ReadOnlyRepository(SqliteRepository):
    def _rows(self, sql: str, args: tuple = ()) -> list[dict]:
        uri = Path(self.path).resolve().as_uri() + "?mode=ro"
        with closing(sqlite3.connect(uri, uri=True)) as connection:
            connection.row_factory = sqlite3.Row
            return [dict(row) for row in connection.execute(sql, args)]

    def validate(self) -> list[str]:
        return [str(row) for row in self._rows("PRAGMA foreign_key_check")]


class ProjectRepository(ReadOnlyRepository):
    def __init__(self, path: str, project: dict):
        super().__init__(path)
        self.project = project

    def get_project(self, project_id: str) -> dict:
        if self.project["id"] != project_id:
            raise KeyError(project_id)
        return self.project

    def _provider(self, row: dict) -> dict:
        provider = super()._provider(row)
        provider["services"] = [ALIASES.get(code, code) for code in provider["services"]]
        return provider

    def portfolio_for(self, provider_id: str) -> list[dict]:
        entries = super().portfolio_for(provider_id)
        for entry in entries:
            entry["services"] = [ALIASES.get(code, code) for code in entry["services"]]
        return entries


def constraint_context(project: dict) -> dict:
    return dict(project, minimum_price_is_estimate=True)


class MatchingTools:
    def __init__(self, db_path: str | os.PathLike):
        self.db_path = os.fspath(db_path)

    def _repo(self, project: dict) -> ProjectRepository:
        return ProjectRepository(self.db_path, constraint_context(project))

    def search_providers(self, project: dict, search_mode: SearchMode) -> list[dict]:
        repo = self._repo(project)
        rows = tools.search_providers({"project_id": project["id"]}, search_mode, repo=repo)
        eligible = {
            provider_id for provider_id in {row["provider_id"] for row in rows}
            if not has_failed(check_constraints(repo.get_provider(provider_id), repo.project))
        }
        return [row for row in rows if row["provider_id"] in eligible]

    def inspect_provider(self, provider_id: str) -> dict:
        return tools.inspect_provider(provider_id, repo=self._repo({}))

    def rank_candidates(self, project: dict, candidate_ids: list[str]) -> list[dict]:
        policy = f"{project['project_type']}_v1"
        repo = self._repo(project)
        profiles = {provider_id: repo.get_provider(provider_id) for provider_id in set(candidate_ids)}
        rows = tools.rank_candidates(project["id"], sorted(profiles),
                                     policy if policy in POLICIES else "documentary_v1", repo=repo)
        rows = [row for row in rows if not has_failed(row["constraint_checks"])]

        def order(row):
            profile = profiles[row["provider_id"]]
            minimum = profile["price_min_sar"]
            availability = profile["available_from_days"]
            known_fit = sum(check["status"] == "met" for check in row["constraint_checks"].values())
            return (not row["eligible_primary"], -(row["technical_fit_score"] or 0), -known_fit,
                    minimum is None, minimum or 0, availability is None, availability or 0,
                    row["provider_id"], row["target_service_code"] or "")

        return sorted(rows, key=order)

    def search_alternatives(self, project: dict,
                            strategy: Literal["other_city", "partial_scope"]) -> list[dict]:
        if project.get("mode_matching") == "level_service":
            return [dict(row, difference_note="مقر مختلف مع تغطية معلنة لمدينة المشروع.")
                    for row in self.rank_candidates(project, [provider["id"]
                            for provider in self._repo(project).list_providers()])
                    if strategy == "other_city" and row["eligible_primary"]
                    and row["score_breakdown"]["city"] == 0.5]
        return tools.search_alternatives(project["id"], strategy, repo=self._repo(project))
