import copy
import json
import os
import sqlite3
import tempfile
from pathlib import Path

import pytest

from backend.app.db import seed
from backend.app.db.database import connect, ensure_demo_db, reset_demo_db, session
from backend.app.db.public_import import import_bundle, load_bundle, validate_bundle
from backend.app.db.sqlite_repository import SqliteRepository
from matching.ranking import rank_candidates_impl
from matching.repository import DEFAULT_FIXTURES, InMemoryRepository
from matching.retrieval import search_providers_impl
from nasaq_contract import catalog
from ._helpers import new_db

V1_SCHEMA = Path(__file__).with_name("fixtures") / "schema_v1.sql"


def canonical_fixture() -> dict:
    data = json.loads(Path(DEFAULT_FIXTURES).read_text(encoding="utf-8"))
    for row in data["providers"] + data["portfolio"]:
        row["services"] = [catalog.canonical(c) for c in row["services"]]
    for project in data["projects"]:
        for r in project["requirements"]:
            r["code"] = catalog.canonical(r["code"])
    data["catalog"] = [{"code": catalog.canonical(s["code"])} for s in data["catalog"]]
    return data


def test_sqlite_fk_integrity_and_repo_validate():
    assert SqliteRepository(new_db(public=True, showcase=True)).validate() == []


def test_reset_refuses_non_demo_database_names():
    path = os.path.join(tempfile.mkdtemp(), "production.sqlite")
    with pytest.raises(ValueError):
        reset_demo_db(path)
    assert not os.path.exists(path)


def test_seed_uses_only_canonical_or_flagged_legacy_codes():
    repo = SqliteRepository(new_db(public=True, showcase=True))
    with connect(repo.path) as conn:
        rows = {r["code"]: r["status"] for r in conn.execute("SELECT code, status FROM services")}
    assert set(catalog.legacy_aliases()).isdisjoint(rows)
    assert {c for c, s in rows.items() if s == "legacy_synthetic"} == set(catalog.legacy_synthetic_codes())
    assert {c for c, s in rows.items() if s != "legacy_synthetic"} == set(catalog.labels())


def test_sqlite_repo_gives_same_engine_results_as_fixtures():
    sql, mem = SqliteRepository(new_db()), InMemoryRepository(canonical_fixture())
    for pid, mode in (("P-DOC-001", "tag_only"), ("P-DOC-001", "portfolio_and_capabilities"),
                      ("P-EDIT-001", "tag_only"), ("P-EXH-001", "portfolio_and_capabilities")):
        assert search_providers_impl(sql, {"project_id": pid}, mode) == search_providers_impl(mem, {"project_id": pid}, mode)
    ids = ["PROV-003F", "PROV-007J", "PROV-001A"]
    assert rank_candidates_impl(sql, "P-DOC-001", ids, "documentary_v1") == rank_candidates_impl(mem, "P-DOC-001", ids, "documentary_v1")
    exh = ["PROV-004A", "PROV-005B", "PROV-003E"]
    assert rank_candidates_impl(sql, "P-EXH-001", exh, "exhibition_v1") == rank_candidates_impl(mem, "P-EXH-001", exh, "exhibition_v1")


def test_v1_database_is_migrated_in_place_without_losing_rows(tmp_path):
    path = str(tmp_path / "old-demo.sqlite")
    data = json.loads(Path(DEFAULT_FIXTURES).read_text(encoding="utf-8"))
    with session(path) as conn:
        conn.executescript(V1_SCHEMA.read_text(encoding="utf-8"))
        conn.executemany("INSERT INTO services VALUES (?,?)", [(s["code"], s["label_ar"]) for s in data["catalog"]])
        conn.execute("INSERT INTO projects(id,description_ar,created_at) VALUES ('P-OLD','قديم','2026-01-01')")
        conn.execute("INSERT INTO requirements_project(project_id,service_code,origin,state) "
                     "VALUES ('P-OLD','editing.film','explicit','confirmed')")
    ensure_demo_db(path)
    ensure_demo_db(path)                       # idempotent
    repo = SqliteRepository(path)
    assert repo.get_project("P-OLD")["requirements"][0]["code"] == "film.editing"
    assert "editing.film" not in repo.catalog_codes()
    assert repo.validate() == []


def test_public_import_is_repeatable_and_keeps_provenance(tmp_path):
    path = str(tmp_path / "public-demo.sqlite")
    reset_demo_db(path, include_synthetic=False)
    bundle = load_bundle()
    assert validate_bundle(bundle) == []
    for _ in range(2):
        with session(path) as conn:
            import_bundle(conn, bundle)
    with connect(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM providers").fetchone()[0] == len(bundle["providers"])
        assert conn.execute("SELECT COUNT(*) FROM projects_portfolio").fetchone()[0] == len(bundle["portfolios"])
        assert conn.execute("SELECT COUNT(*) FROM providers WHERE is_synthetic_demo != 0 OR source_url IS NULL "
                            "OR verification != 'self_reported'").fetchone()[0] == 0
        assert conn.execute("SELECT COUNT(*) FROM providers WHERE price_min_sar IS NOT NULL "
                            "OR available_from_days IS NOT NULL").fetchone()[0] == 0
        unproven = conn.execute("SELECT delivery FROM projects_portfolio WHERE id='PUB-SARNER-W01'").fetchone()[0]
        assert unproven == "unknown"
        uncoded = conn.execute("SELECT COUNT(*) FROM services_portfolio WHERE portfolio_id='PUB-KCG-W01'").fetchone()[0]
        assert uncoded == 0
    assert SqliteRepository(path).validate() == []


@pytest.mark.parametrize("tamper, expected", [
    (lambda b: b["portfolios"][0].__setitem__("provider_id", "PUB-INNOV"), "not listed"),
    (lambda b: b["providers"][0]["service_codes"].append("made.up"), "unknown service code"),
    (lambda b: b["providers"][0].__setitem__("phone", "000"), "unexpected fields"),
    (lambda b: b["providers"][0].__setitem__("is_synthetic_demo", True), "is_synthetic_demo=false"),
    (lambda b: b["provenance"].pop("PUB-SABBAR"), "missing provenance"),
    (lambda b: b["providers"][0].__setitem__("availability_status", "available"), "availability_status"),
])
def test_public_bundle_validation_rejects_unsupported_records(tamper, expected):
    bundle = copy.deepcopy(load_bundle())
    tamper(bundle)
    assert any(expected in error for error in validate_bundle(bundle))


def test_seed_command_rebuilds_and_reimports_without_duplicates(tmp_path, capsys):
    path = str(tmp_path / "seed-demo.sqlite")
    assert seed.main(["--db", path, "--reset", "--dataset", "all"]) == 0
    first = json.loads(capsys.readouterr().out)
    assert seed.main(["--db", path, "--dataset", "public"]) == 0
    second = json.loads(capsys.readouterr().out)
    assert first["providers"] == second["providers"] and first["integrity_errors"] == []
    assert first["providers"]["public_source"] == 12
    assert seed.main(["--db", path, "--validate-only"]) == 0


def test_demo_showcase_is_added_to_existing_data_and_matches_named_providers(tmp_path):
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


def test_readonly_tools_cannot_write(tmp_path):
    from matching.sqlite_tools import ReadOnlyRepository
    repo = ReadOnlyRepository(new_db())
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        repo._rows("DELETE FROM providers")
