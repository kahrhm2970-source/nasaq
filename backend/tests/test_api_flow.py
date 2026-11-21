import json

from backend.app.db.database import connect
from backend.app.service import ApiError
from matching.agent_adapters import build_registry
from ._helpers import EDIT, EXH, FILM, confirm_all, full_flow, new_service


def _err(fn, *a):
    try:
        fn(*a)
    except ApiError as e:
        return e
    raise AssertionError("expected ApiError")


def test_film_end_to_end_from_sqlite_with_agentic_trace():
    svc = new_service()
    analysis, res = full_flow(svc, FILM)
    assert analysis["mode_matching"] == "level_project"
    states = {r["code"]: r["state"] for r in analysis["requirements"]}
    assert states["scriptwriting.film"] == "completed"            # completed is never searched
    assert res["status_run"] == "completed" and res["is_simulated"] is True
    prim = [r for r in res["recommendations"] if r["recommendation_type"] == "primary"]
    assert prim[0]["provider_id"] == "PROV-003F" and prim[0]["availability"] == "unknown"
    searches = [e for e in res["events"] if e["tool_name"] == "providers_search" and e["event_type"] == "tool_call"]
    assert len(searches) == 2                                      # weak first search -> broader search
    assert all(e["is_simulated"] is True and e["timestamp"] is None for e in res["events"])
    # evidence belongs to the same provider
    owned = {e["id"] for e in svc.repo.portfolio_for("PROV-003F")}
    assert prim[0]["refs_evidence"] and set(prim[0]["refs_evidence"]) <= owned


def test_counter_case_no_unnecessary_broader_search():
    svc = new_service()
    analysis, res = full_flow(svc, EDIT)
    assert analysis["mode_matching"] == "level_service" and res["status_run"] == "completed"
    searches = [e for e in res["events"] if e["tool_name"] == "providers_search" and e["event_type"] == "tool_call"]
    assert len(searches) == 1
    assert res["recommendations"][0]["target_service_code"] == "editing.film"


def test_exhibition_scenario_primary_is_integrated_company():
    svc = new_service()
    _, res = full_flow(svc, EXH)
    assert res["status_run"] == "completed"
    ids = {r["provider_id"]: r["recommendation_type"] for r in res["recommendations"]}
    assert ids["PROV-005B"] == "primary"
    assert ids.get("PROV-003E", "alternative") == "alternative" and ids.get("PROV-004A", "alternative") == "alternative"


def test_run_is_persisted_and_readable():
    svc = new_service()
    _, res = full_flow(svc, FILM)
    got = svc.get_run(res["run_id"])
    assert got["status_run"] == "completed" and got["result"]["recommendations"] == res["recommendations"]
    assert [e["sequence"] for e in got["events"]] == list(range(1, len(got["events"]) + 1))
    with connect(svc.db_path) as c:
        assert c.execute("SELECT COUNT(*) FROM events_agent WHERE run_id=? AND is_simulated=1",
                         (res["run_id"],)).fetchone()[0] == len(res["events"])
        assert c.execute("SELECT COUNT(*) FROM results_matching WHERE run_id=?", (res["run_id"],)).fetchone()[0] == len(res["recommendations"])


def test_structured_errors_and_no_fabricated_results():
    svc = new_service()
    a = svc.analyze_project({"description": FILM})
    assert _err(svc.run_match, a["project_id"]).code == "requirements_not_confirmed"
    assert _err(svc.confirm_requirements, a["project_id"], {"requirements": [{"code": "made.up", "state": "confirmed"}]}).code == "unknown_service_code"
    assert _err(svc.confirm_requirements, a["project_id"], {"requirements": [{"code": "production.film", "state": "done"}]}).code == "invalid_state"
    assert _err(svc.analyze_project, {"description": ""}).status == 422
    assert _err(svc.analyze_project, {"description": "x" * 2001}).status == 422
    assert _err(svc.analyze_project, {"description": FILM, "budget_sar": -5}).status == 422
    assert _err(svc.run_match, "PRJ-NOPE").status == 404
    assert _err(svc.get_run, "RUN-NOPE").status == 404


def test_ambiguous_request_returns_question_and_blocks_match():
    svc = new_service()
    a = svc.analyze_project({"description": "أريد فيلماً"})
    assert a["clarifying_question"] and a["mode_matching"] is None
    confirm_all(svc, a["project_id"], a)
    assert _err(svc.run_match, a["project_id"]).code == "mode_not_set"


def test_tool_failure_marks_run_failed_without_recommendations():
    def factory(repo):
        reg = build_registry(repo)
        reg._tools["providers_search"] = lambda args: (_ for _ in ()).throw(ConnectionError("db down"))
        return reg
    from matching.agent_adapters import build_registry
    svc = new_service(registry_factory=factory)
    a = svc.analyze_project({"description": FILM})
    confirm_all(svc, a["project_id"], a)
    res = svc.run_match(a["project_id"])
    assert res["status_run"] == "failed" and res["recommendations"] == []
    assert any(e["event_type"] == "failed_tool" for e in res["events"])


def test_validator_rejects_tampered_results():
    from backend.app.contracts.validators import validate_match_result
    svc = new_service()
    _, res = full_flow(svc, FILM)
    assert validate_match_result(res, svc.repo) == []
    bad = json.loads(json.dumps(res))
    bad["recommendations"][0]["refs_evidence"] = ["PF-005B-01"]          # another provider's work
    bad["recommendations"][0]["gap_service_codes"] = ["production.film"]
    bad["recommendations"].append({**bad["recommendations"][0], "provider_id": "PROV-FAKE"})
    errs = validate_match_result(bad, svc.repo)
    assert any("not owned" in e for e in errs) and any("gaps" in e for e in errs) and any("never invent" in e for e in errs)
