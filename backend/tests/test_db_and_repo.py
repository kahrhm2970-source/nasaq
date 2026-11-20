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
