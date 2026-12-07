"""Handoff P0 scenarios (Section 5 of the engineering handoff), offline with injected fake models."""
import pytest

from backend.tests.fake_model import DemoModel
from agent.model import ModelError
from backend.app.db.database import connect
from backend.app.service import ApiError, MatchingService
from ._helpers import ScriptedModel, analyze_confirm_match, explicit, new_db, new_service

TOOLS = {"select_matching_strategy", "switch_strategy", "search_providers", "rank_candidates",
         "inspect_provider", "finish_matching"}


def _err(fn, *a):
    with pytest.raises(ApiError) as caught:
        fn(*a)
    return caught.value


def _tools(result):
    return [e["tool_name"] for e in result["events"] if e["tool_name"]]


def _count(path, table):
    with connect(path) as conn:
        return conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


# ---------------------------------------------------------------- P0.1 no rule-based fallback
def test_missing_key_returns_503_and_never_falls_back(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    path = new_db()
    svc = MatchingService(path)
    assert svc.agent_status() == {"ready": False, "simulated": False}
    projects = _count(path, "projects")
    error = _err(svc.analyze_project, {"description": "أحتاج مونتاج فيلم وثائقي في الرياض"})
    assert (error.status, error.code) == (503, "agent_not_configured")
    assert _count(path, "projects") == projects                     # nothing stored, nothing invented
    error = _err(svc.run_match, "P-EDIT-001")
    assert error.status == 503 and _count(path, "runs_matching") == 0


def test_model_errors_on_analysis_are_502_without_raw_details():
    class Broken(DemoModel):
        def analyze(self, request, catalog):
            raise ModelError("OpenAI request failed (HTTP 500).")

    class Malformed(DemoModel):
        def analyze(self, request, catalog):
            return {"requirements": [{"service_code": "made.up", "source": "explicit", "state": "proposed"}]}

    for model in (Broken(), Malformed()):
        svc = new_service(model)
        before = _count(svc.db_path, "projects")
        error = _err(svc.analyze_project, {"description": "وصف"})
        assert (error.status, error.code) == (502, "agent_analysis_failed")
        assert "HTTP" not in error.message and "made.up" not in error.message
        assert _count(svc.db_path, "projects") == before


def test_model_failure_during_matching_persists_a_failed_run_without_results():
    class TimesOut(ScriptedModel):
        def choose(self, history, options):
            raise ModelError("OpenAI request failed (TimeoutError).")

    svc = new_service(TimesOut({"project_type": "documentary", "city": "Riyadh",
                                "requirements": explicit("film.editing")}))
    _, result = analyze_confirm_match(svc)
    assert result["status_run"] == "failed" and result["recommendations"] == []
    assert result["mode_matching"] is None
    assert svc.get_run(result["run_id"])["result"]["status_run"] == "failed"
    assert set(_tools(result)) <= TOOLS


def test_structured_input_errors():
    svc = new_service()
    a = svc.analyze_project({"description": "أحتاج متخصصاً مستقلاً للمونتاج فقط لفيلم وثائقي في الرياض."})
    pid = a["project_id"]
    assert _err(svc.run_match, pid).code == "requirements_not_confirmed"
    assert _err(svc.confirm_requirements, pid, {"requirements": [{"code": "made.up", "state": "confirmed"}]}).code == "unknown_service_code"
    assert _err(svc.confirm_requirements, pid, {"requirements": [{"code": "film.editing", "state": "done"}]}).code == "invalid_state"
    assert _err(svc.confirm_requirements, pid, {"requirements": [{"code": "film.editing", "state": "confirmed"}],
                                                "mode_matching": "level_service"}).code == "mode_not_user_selectable"
    assert _err(svc.analyze_project, {"description": ""}).status == 422
    assert _err(svc.analyze_project, {"description": "x" * 2001}).status == 422
    assert _err(svc.analyze_project, {"description": "وصف", "budget_sar": -5}).status == 422
    assert _err(svc.run_match, "PRJ-NOPE").status == 404
    assert _err(svc.get_run, "RUN-NOPE").status == 404
    assert _err(svc.run_match, "P-DOC-001").code == "legacy_service_code"   # old broad synthetic code


# ---------------------------------------------------------------- P0.2 the agent chooses the strategy
ACTION = {"project_type": "action_film", "city": "Jeddah", "budget_sar": 100_000, "deadline_days": 60,
          "start_in_days": 21, "delivery_preference": "unsure",
          "requirements": explicit("film.production_management", "film.directing", "film.cinematography",
                                   "film.location_sound", "film.editing")}


def test_agent_selects_project_level_for_integrated_scope_without_user_choice():
    svc = new_service(ScriptedModel(ACTION), showcase=True)
    proposal, result = analyze_confirm_match(svc)
    assert proposal["user_delivery_preference"] is None and "mode_matching" not in proposal
    assert result["mode_matching"] == "level_project"
    assert result["strategy"]["strategy_source"] == "agent"
    assert result["strategy"]["agent_selected_strategy"] == "project_level"
    assert _tools(result)[0] == "select_matching_strategy"
    assert result["status_run"] == "completed"
    assert result["recommendations"][0]["provider_id"] == "DEMO-ACT-01"
    assert result["recommendations"][0]["is_synthetic_demo"] is True


def test_agent_selects_service_level_for_a_single_service():
    svc = new_service(ScriptedModel({"project_type": "documentary", "city": "Riyadh",
                                     "requirements": explicit("film.editing")}))
    _, result = analyze_confirm_match(svc)
    assert result["mode_matching"] == "level_service" and result["status_run"] == "completed"
    assert result["recommendations"][0]["target_service_code"] == "film.editing"


def test_model_project_type_variant_is_normalised_before_matching():
    # Live run 2026-12-07: the model returned film.documentary, which matched no documentary work.
    svc = new_service(ScriptedModel({"project_type": "film.documentary", "city": "Riyadh",
                                     "requirements": explicit("film.editing")}))
    proposal, result = analyze_confirm_match(svc)
    assert proposal["project_type"] == "documentary"
    assert result["status_run"] == "completed"
    assert result["recommendations"][0]["target_service_code"] == "film.editing"


def test_model_city_spelling_is_normalised_and_checked_like_the_canonical_name():
    def run(city):
        svc = new_service(ScriptedModel({"project_type": "documentary", "city": city,
                                         "requirements": explicit("film.editing")}))
        return analyze_confirm_match(svc)
    canonical_proposal, canonical = run("Riyadh")
    for spelling in ("الرياض", "riyadh", "الرياص"):
        proposal, result = run(spelling)
        assert proposal["city"] == "Riyadh"
        assert ([r["provider_id"] for r in result["recommendations"]]
                == [r["provider_id"] for r in canonical["recommendations"]])
        assert ([r["constraint_checks"]["city"]["status"] for r in result["recommendations"]]
                == [r["constraint_checks"]["city"]["status"] for r in canonical["recommendations"]])
    assert canonical_proposal["city"] == "Riyadh"


def test_user_edited_project_type_is_normalised_or_rejected():
    svc = new_service(ScriptedModel({"project_type": None, "requirements": explicit("film.editing")}))
    proposal = svc.analyze_project({"description": "مونتاج"})
    body = {"requirements": [{"code": "film.editing", "state": "confirmed"}]}
    assert _err(svc.confirm_requirements, proposal["project_id"], dict(body, project_type="فيلم")).status == 422
    assert svc.confirm_requirements(proposal["project_id"],
                                    dict(body, project_type="Documentary Film"))["project_type"] == "documentary"


def test_agent_replans_to_service_level_when_no_integrated_evidence_exists():
    heritage = {"project_type": "heritage_restoration", "city": "Riyadh",
                "requirements": explicit("heritage.restoration", "heritage.conservation")}
    svc = new_service(ScriptedModel(heritage), public=True)
    _, result = analyze_confirm_match(svc)
    assert result["strategy"]["strategies_tried"] == ["project_level", "service_level"]
    assert result["strategy"]["replanned"] is True
    assert "switch_strategy" in _tools(result) and set(_tools(result)) <= TOOLS
    assert result["mode_matching"] == "level_service" and result["status_run"] == "completed"
    targets = {r["target_service_code"] for r in result["recommendations"] if r["recommendation_type"] == "primary"}
    assert targets == {"heritage.restoration", "heritage.conservation"}
    for rec in result["recommendations"]:
        assert rec["is_synthetic_demo"] is False and rec["data_source"] == "public_source"
        assert rec["verification"] == "self_reported" and rec["source_url"].startswith("https://")
        assert rec["constraint_checks"]["budget"]["status"] == "unknown"
        assert rec["constraint_checks"]["availability"]["status"] == "unknown"
        assert rec["constraint_values"]["price_status"] == "quote_required"
        assert rec["provider_id"] != "PUB-KCG"          # its works list no service codes: not evidence


def test_explicit_user_preference_is_binding_and_not_overridden():
    heritage = {"project_type": "heritage_restoration", "city": "Riyadh", "delivery_preference": "end_to_end",
                "requirements": explicit("heritage.restoration", "heritage.conservation")}
    svc = new_service(ScriptedModel(heritage), public=True)
    proposal, result = analyze_confirm_match(svc)
    assert proposal["user_delivery_preference"] == "end_to_end"
    assert result["strategy"]["strategy_source"] == "user_preference"
    assert result["strategy"]["strategies_tried"] == ["project_level"]
    assert "switch_strategy" not in _tools(result) and "select_matching_strategy" not in _tools(result)
    assert result["status_run"] == "no_suitable_match" and result["recommendations"] == []
    assert result["stop_reason_ar"]


def test_public_exhibition_uses_explicit_type_equivalence_and_shows_alternative():
    exhibition = {"project_type": "exhibition", "city": "Riyadh",
                  "requirements": explicit("exhibition.spatial_design", "exhibition.fabrication")}
    svc = new_service(ScriptedModel(exhibition), public=True)
    _, result = analyze_confirm_match(svc)
    assert result["mode_matching"] == "level_project" and result["status_run"] == "completed"
    ids = {r["provider_id"]: r["recommendation_type"] for r in result["recommendations"]}
    assert set(ids) <= {"PUB-PRIMIA", "PUB-DEEP"} and list(ids.values()).count("primary") == 1
    for rec in result["recommendations"]:
        assert rec["portfolio_evidence"] and all(w["source_url"] for w in rec["portfolio_evidence"])


def test_known_failed_constraint_never_appears_in_a_primary():
    svc = new_service(ScriptedModel(dict(ACTION, budget_sar=25_000)), showcase=True)
    _, result = analyze_confirm_match(svc)
    # Every integrated provider's recorded minimum exceeds the budget, so project level has no
    # eligible primary; the agent re-plans to service level (the total budget is not split per service).
    assert result["strategy"]["strategies_tried"] == ["project_level", "service_level"]
    assert result["mode_matching"] == "level_service"
    for rec in result["recommendations"]:
        if rec["recommendation_type"] == "primary":
            assert all(check["status"] != "failed" for check in rec["constraint_checks"].values())


def test_no_candidates_returns_clear_empty_result():
    music = {"project_type": "music_production", "city": "Riyadh",
             "requirements": explicit("music.recording")}
    svc = new_service(ScriptedModel(music), public=True)       # Brovah lists no works -> no evidence
    _, result = analyze_confirm_match(svc)
    assert result["status_run"] == "no_suitable_match" and result["recommendations"] == []
    assert result["is_synthetic_demo"] is False


def test_run_is_persisted_and_readable_with_strategy():
    svc = new_service(ScriptedModel(ACTION), showcase=True)
    _, result = analyze_confirm_match(svc)
    got = svc.get_run(result["run_id"])["result"]
    assert got["recommendations"] == result["recommendations"]
    assert got["strategy"] == result["strategy"]
    assert got["contract_version"] == "1.2-proposed"
    assert [e["sequence"] for e in got["events"]] == list(range(1, len(got["events"]) + 1))


# ---------------------------------------------------------------- model-written strategy explanation
class Explaining(ScriptedModel):
    def __init__(self, analysis, text):
        super().__init__(analysis)
        self.text = text

    def choose(self, history, options):
        call_id, name, args = super().choose(history, options)
        if "explanation_ar" in options[0]["function"]["parameters"]["properties"]:
            args["explanation_ar"] = self.text
        return call_id, name, args


def test_model_explanation_is_kept_separate_normalised_and_bounded():
    from agent.service import EXPLANATION_MAX_CHARS
    svc = new_service(Explaining(ACTION, "  الخدمات\nمترابطة   " + "ت" * 400), showcase=True)
    _, result = analyze_confirm_match(svc)
    item, = result["strategy"]["agent_explanations"]
    assert item["step"] == "select_matching_strategy"
    assert item["text_ar"].startswith("الخدمات مترابطة ت") and len(item["text_ar"]) == EXPLANATION_MAX_CHARS
    # the fixed, validated rationale still drives the event; the free text never replaces it
    plan = next(e for e in result["events"] if e["tool_name"] == "select_matching_strategy")
    assert plan["reason_summary_ar"] and "ت" * 50 not in plan["reason_summary_ar"]
    assert svc.get_run(result["run_id"])["result"]["strategy"]["agent_explanations"] == [item]


def test_simulated_model_writes_no_explanation_and_non_text_is_rejected():
    _, result = analyze_confirm_match(new_service(ScriptedModel(ACTION), showcase=True))
    assert result["strategy"]["agent_explanations"] == []
    _, result = analyze_confirm_match(new_service(Explaining(ACTION, {"x": 1}), showcase=True))
    assert result["status_run"] == "failed" and result["recommendations"] == []
