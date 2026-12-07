"""Offline tests for the analysis evaluation (agent/evaluate.py). Fake models are injected
explicitly; nothing here calls OpenAI or reads OPENAI_API_KEY."""
import copy
import json

import pytest

from agent import evaluate
from agent.model import ModelError
from agent.service import AgentService

DOC = evaluate.load_cases()
CASES = {case["id"]: case for case in DOC["cases"]}

F01_ANALYSIS = {
    "requirements": [
        {"service_code": "film.editing", "source": "explicit", "state": "proposed", "note": "مونتير مستقل",
         "evidence_quote": "مونتير مستقل", "evidence_segment": None},
        {"service_code": "film.color_grading", "source": "explicit", "state": "proposed", "note": "",
         "evidence_quote": "تصحيح ألوان", "evidence_segment": None},
        {"service_code": "film.cinematography", "source": "explicit", "state": "completed", "note": "",
         "evidence_quote": "التصوير خلص", "evidence_segment": None},
    ],
    "unmapped_requirements": [], "project_type": "film.documentary", "project_type_label_ar": "فيلم وثائقي",
    "city": None, "budget_sar": 40000, "deadline_days": 30, "start_in_days": None, "start_month": None,
    "duration_minutes": None, "delivery_preference": "unsure", "clarifying_question": None,
}


class FakeAnalysisModel:
    """Returns a fixed analysis per case description; raises ModelError for unknown ones."""
    is_simulated = True
    model = "fake-analysis"

    def __init__(self, by_description):
        self.by_description = by_description

    def analyze(self, request, catalog):
        try:
            return copy.deepcopy(self.by_description[request["description_ar"]])
        except KeyError:
            raise ModelError("OpenAI request failed (HTTP 500).") from None


def test_case_file_is_valid_and_spans_cultural_sectors():
    assert evaluate.validate_cases(DOC) == []
    assert len(DOC["cases"]) >= 20
    assert {"film", "exhibition", "heritage", "music", "theatre"} <= {case["sector"] for case in DOC["cases"]}
    for case in DOC["cases"]:  # expected explicit evidence must be checkable against the brief itself
        assert case["description_ar"].strip() and case["expect"]


@pytest.mark.parametrize("tamper, message", [
    (lambda c: c["expect"]["required"][0].update(code="film.editting"), "unknown service code"),
    (lambda c: c["expect"].update(city="Jidda"), "canonical"),
    (lambda c: c["expect"].update(budget=1), "unknown expectation keys"),
    (lambda c: c["expect"]["required"][0].update(state="confirmed"), "invalid state"),
    (lambda c: c["expect"].update(project_type="documentary"), "project_type must be"),
])
def test_invalid_expectations_are_reported(tamper, message):
    doc = {"cases": [copy.deepcopy(CASES["F01"])]}
    tamper(doc["cases"][0])
    assert any(message in error for error in evaluate.validate_cases(doc))


def test_correct_analysis_passes_every_check_through_the_real_service():
    service = AgentService(FakeAnalysisModel({CASES["F01"]["description_ar"]: F01_ANALYSIS}))
    report = evaluate.run_evaluation(service, DOC, case_ids=["F01"])
    [run] = report["runs"]
    assert run["error"] is None
    assert [check for check in run["checks"] if not check["ok"]] == []
    assert run["output"]["project_type"] == "documentary"  # normalised by the service, then scored
    assert report["meta"]["is_simulated"] is True
    assert report["summary"]["runs_fully_passed"] == 1


def test_wrong_state_ungrounded_quote_and_extra_suggestion_fail():
    analysis = copy.deepcopy(F01_ANALYSIS)
    analysis["requirements"][2]["state"] = "proposed"           # completed work offered again
    analysis["requirements"][1]["evidence_quote"] = "تلوين"      # not in the brief: dropped by grounding
    analysis["requirements"].append({"service_code": "film.subtitling", "source": "inferred", "state": "proposed",
                                     "note": "للعرض", "evidence_quote": None, "evidence_segment": None})
    analysis["budget_sar"] = 60000
    service = AgentService(FakeAnalysisModel({CASES["F01"]["description_ar"]: analysis}))
    [run] = evaluate.run_evaluation(service, DOC, case_ids=["F01"])["runs"]
    failed = {check["check"] for check in run["checks"] if not check["ok"]}
    assert failed == {"required film.cinematography=completed", "required film.color_grading=proposed",
                      "max_inferred", "budget_sar"}


def test_check_case_rules():
    project = {
        "project_type": "theatre_production", "city": "Khobar", "user_delivery_preference": None,
        "clarifying_question": None, "budget_sar": None, "deadline_days": 60,
        "unmapped_requirements": ["والإضاءة المسرحية"],
        "requirements": [
            {"service_code": "theatre.scenic_design", "source": "explicit", "state": "proposed"},
            {"service_code": "exhibition.lighting", "source": "inferred", "state": "proposed"},
        ],
    }
    expect = {"project_type": {"in": ["theatre_production"]}, "city": "Khobar", "budget_sar": None,
              "deadline_days": 60, "delivery_preference": None,
              "required": [{"code": "theatre.scenic_design", "state": "proposed", "source": "explicit"},
                           {"code": "theatre.scenic_fabrication", "state": "proposed"},
                           {"any_of": ["film.editing", "theatre.scenic_design"], "state": "proposed"}],
              "forbidden_active": ["exhibition.lighting"], "suggestions_within": ["theatre."],
              "unmapped_contains": ["الإضاءة"], "clarifying_question": False, "max_explicit_active": 1}
    results = {check["check"]: check["ok"] for check in evaluate.check_case(expect, project)}
    assert results.pop("required theatre.scenic_fabrication=proposed") is False
    assert results.pop("not active exhibition.lighting") is False
    assert results.pop("suggestions_within") is False
    assert all(results.values()), results
    assert evaluate.check_case({"project_type": None}, {"project_type": "film"})[0]["ok"] is False
    assert evaluate.check_case({"project_type": {"not_in": ["film"]}}, {"project_type": None})[0]["ok"] is False


def test_model_error_is_recorded_not_scored_and_report_is_marked_simulated():
    service = AgentService(FakeAnalysisModel({}))
    report = evaluate.run_evaluation(service, DOC, repeat=2, case_ids=["X01"])
    assert report["summary"]["errors"] == 2 and report["summary"]["checks_total"] == 0
    assert report["summary"]["runs_fully_passed"] == 0
    markdown = evaluate.to_markdown(report)
    assert "SIMULATED" in markdown and "HTTP 500" in markdown


def test_unstable_checks_across_repeats_are_listed():
    runs = [{"case": "A", "attempt": i, "error": None,
             "checks": [{"check": "city", "category": "city", "ok": ok}]} for i, ok in ((1, True), (2, False))]
    assert evaluate.summarize(runs)["unstable_checks"] == ["A · city"]


def test_unknown_case_id_is_rejected():
    with pytest.raises(ValueError):
        evaluate.run_evaluation(AgentService(FakeAnalysisModel({})), DOC, case_ids=["NOPE"])


def test_command_line_refuses_without_key_and_writes_nothing(monkeypatch, tmp_path, capsys):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    out = tmp_path / "results"
    assert evaluate.main(["--out-dir", str(out), "--case", "F01"]) == 2
    assert "OPENAI_API_KEY" in capsys.readouterr().err
    assert not out.exists()


def test_parallel_workers_keep_case_order_and_results():
    analyses = {CASES["F01"]["description_ar"]: F01_ANALYSIS}
    serial = evaluate.run_evaluation(AgentService(FakeAnalysisModel(analyses)), DOC, repeat=2,
                                     case_ids=["F01", "X01"])
    parallel = evaluate.run_evaluation(AgentService(FakeAnalysisModel(analyses)), DOC, repeat=2,
                                       case_ids=["F01", "X01"], workers=4)
    order = [(run["case"], run["attempt"]) for run in parallel["runs"]]
    assert order == [("F01", 1), ("F01", 2), ("X01", 1), ("X01", 2)]
    assert parallel["summary"] == serial["summary"]


def test_quick_cases_exist_and_cover_every_sector():
    assert set(evaluate.QUICK_CASES) <= set(CASES)
    assert {CASES[cid]["sector"] for cid in evaluate.QUICK_CASES} >= {"film", "exhibition", "heritage", "music", "theatre"}
