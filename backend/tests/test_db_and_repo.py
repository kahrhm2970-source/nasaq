import os
import tempfile

from backend.app.db.database import reset_demo_db
from backend.app.db.sqlite_repository import SqliteRepository
from matching.agent_adapters import build_registry
from matching.ranking import rank_candidates_impl
from matching.repository import InMemoryRepository
from matching.retrieval import search_providers_impl
from ._helpers import new_service


def test_sqlite_fk_integrity_and_repo_validate():
    svc = new_service()
    assert svc.repo.validate() == []


def test_reset_refuses_non_demo_database_names():
    path = os.path.join(tempfile.mkdtemp(), "production.sqlite")
    try:
        reset_demo_db(path)
        assert False
    except ValueError:
        assert not os.path.exists(path)


def test_sqlite_repo_gives_same_engine_results_as_fixtures():
    sql, mem = new_service().repo, InMemoryRepository.from_json()
    for pid, mode in (("P-DOC-001", "tag_only"), ("P-DOC-001", "portfolio_and_capabilities"),
                      ("P-EDIT-001", "tag_only"), ("P-EXH-001", "portfolio_and_capabilities")):
        assert search_providers_impl(sql, {"project_id": pid}, mode) == search_providers_impl(mem, {"project_id": pid}, mode)
    ids = ["PROV-003F", "PROV-007J", "PROV-001A"]
    assert rank_candidates_impl(sql, "P-DOC-001", ids, "documentary_v1") == rank_candidates_impl(mem, "P-DOC-001", ids, "documentary_v1")
    exh = ["PROV-004A", "PROV-005B", "PROV-003E"]
    assert rank_candidates_impl(sql, "P-EXH-001", exh, "exhibition_v1") == rank_candidates_impl(mem, "P-EXH-001", exh, "exhibition_v1")


def test_demo_showcase_is_added_to_existing_data_and_matches_named_providers(tmp_path):
    from backend.app.db.database import ensure_demo_db
    from matching.sqlite_tools import MatchingTools

    path = str(tmp_path / "demo-existing.sqlite")
    reset_demo_db(path)
    repo = SqliteRepository(path)
    original = repo.list_providers()
    ensure_demo_db(path)
    ensure_demo_db(path)
    added = [provider for provider in repo.list_providers() if provider["id"].startswith("DEMO-")]
    assert len(added) == 8
    assert sum(len(repo.portfolio_for(provider["id"])) for provider in added) == 16
    assert all(repo.get_provider(provider["id"]) == provider for provider in original)
    assert repo.get_project("P-DOC-001")["project_type"] == "documentary"
    assert repo.validate() == []

    tools = MatchingTools(path)
    project = {
        "id": "action-showcase", "project_type": "action_film", "tags_type_project": ["action_film"],
        "city": "Jeddah", "mode_matching": "level_project", "budget_sar": 100_000,
        "start_in_days": 21, "deadline_days": 60,
        "requirements": [{"code": code, "state": "confirmed"} for code in (
            "film.production_management", "film.directing", "film.cinematography",
            "film.location_sound", "film.editing",
        )],
    }
    assert tools.search_providers(project, "tag_only") == []
    broad = tools.search_providers(project, "portfolio_and_capabilities")
    ranked = tools.rank_candidates(project, [row["provider_id"] for row in broad])
    best = ranked[0]
    assert best["provider_id"] == "DEMO-ACT-01" and best["eligible_primary"]
    assert best["refs_evidence"] == ["DEMO-PF-A101", "DEMO-PF-A102"]
    assert best["constraint_checks"]["budget"]["status"] == "unknown"
    assert best["constraint_checks"]["availability"]["status"] == "met"
    expensive_scope = dict(project, budget_sar=25_000)
    options = tools.search_providers(expensive_scope, "portfolio_and_capabilities")
    assert not any(item["eligible_primary"] for item in tools.rank_candidates(
        expensive_scope, [option["provider_id"] for option in options]))
    early_start = dict(project, start_in_days=8)
    options = tools.search_providers(early_start, "portfolio_and_capabilities")
    ranked = tools.rank_candidates(early_start, [option["provider_id"] for option in options])
    assert [item["provider_id"] for item in ranked if item["eligible_primary"]] == ["DEMO-ACT-02"]
