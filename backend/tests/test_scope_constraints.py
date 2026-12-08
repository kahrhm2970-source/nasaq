"""Scope and hard-constraint semantics (handover review R01–R03), offline with injected fake models.

R01: a request outside the catalog stays in the stored scope and in the result, with the user's decision.
R02: an explicit "independent, not a company" requirement is enforced by the engine, not left in a note.
R03: a provider with no recorded coverage for the project city is "unknown", not excluded.
"""
from agent.service import AgentService
from backend.app.db.database import session
from backend.app.service import ApiError, MatchingService
from matching.sqlite_tools import MatchingTools

from ._helpers import ScriptedModel, explicit, new_db

EDIT_FREELANCE = "أحتاج مونتير لفيلم وثائقي في الرياض، مطلوب مونتير مستقل وليس شركة."


def _service(analysis: dict, path: str = None) -> MatchingService:
    return MatchingService(path or new_db(), agent_service=AgentService(ScriptedModel(analysis)))


def _editing(**extra) -> dict:
    return {"requirements": explicit("film.editing"), "project_type": "documentary", "city": "Riyadh",
            "delivery_preference": "specialists", **extra}


def _run(svc: MatchingService, description: str, **confirm) -> tuple[dict, dict]:
    proposal = svc.analyze_project({"description": description})
    svc.confirm_requirements(proposal["project_id"], {
        "requirements": [{"code": "film.editing", "state": "confirmed"}], **confirm})
    return proposal, svc.run_match(proposal["project_id"])


def _set(path: str, sql: str, *args) -> None:
    with session(path) as conn:
        conn.execute(sql, args)


def _project(path: str, project_id: str, **overrides) -> dict:
    return dict(MatchingService(path).repo.get_project(project_id), mode_matching="level_service", **overrides)


def _search(path: str, project_id: str, **overrides) -> set:
    project = _project(path, project_id, **overrides)
    return {row["provider_id"] for row in MatchingTools(path).search_providers(project, "portfolio_and_capabilities")}


def _primaries(result: dict) -> list[str]:
    return [row["provider_id"] for row in result["recommendations"] if row["recommendation_type"] == "primary"]


# ---------------------------------------------------------------- R02 provider type
FREELANCER = dict(required_provider_type="freelancer", required_provider_type_quote="مستقل وليس شركة")


def test_explicit_freelancer_requirement_is_stored_and_met():
    svc = _service(_editing(**FREELANCER))
    proposal, result = _run(svc, EDIT_FREELANCE)
    assert proposal["required_provider_type"] == "freelancer"
    assert proposal["required_provider_type_quote"] == "مستقل وليس شركة"
    assert _primaries(result) == ["PROV-011C"]                          # synthetic independent editor
    check = result["recommendations"][0]["constraint_checks"]["provider_type"]
    assert check["status"] == "met" and "مستقل" in check["note"]
    assert result["required_provider_type"] == "freelancer"


def test_company_never_becomes_primary_against_an_explicit_freelancer_requirement():
    # The review's controlled case: the same provider, changed to a company in a test copy only.
    path = new_db()
    _set(path, "UPDATE providers SET provider_type='company' WHERE id='PROV-011C'")
    _, result = _run(_service(_editing(**FREELANCER), path), EDIT_FREELANCE)
    assert "PROV-011C" not in [row["provider_id"] for row in result["recommendations"]]
    assert result["status_run"] != "completed" or not _primaries(result)


def test_company_specialist_versus_freelancer_with_and_without_the_constraint():
    path = new_db()
    # A second Riyadh editor, registered as a company, with the same kind of evidence.
    _set(path, "UPDATE providers SET provider_type='company', city='Riyadh' WHERE id='PROV-012D'")
    _set(path, "UPDATE areas_service_provider SET city='Riyadh' WHERE provider_id='PROV-012D'")
    _set(path, "UPDATE projects_portfolio SET project_type='documentary' WHERE id='PF-012D-01'")
    svc = _service(_editing(), path)
    proposal = svc.analyze_project({"description": "أحتاج مونتير لفيلم وثائقي في الرياض."})
    svc.confirm_requirements(proposal["project_id"], {"requirements": [{"code": "film.editing", "state": "confirmed"}]})
    project_id = proposal["project_id"]
    assert {"PROV-011C", "PROV-012D"} <= _search(path, project_id)                     # no constraint: both
    assert "PROV-012D" not in _search(path, project_id, required_provider_type="freelancer")
    assert "PROV-011C" in _search(path, project_id, required_provider_type="freelancer")
    assert "PROV-011C" not in _search(path, project_id, required_provider_type="company")
    ranked = MatchingTools(path).rank_candidates(
        _project(path, project_id, required_provider_type="freelancer"), ["PROV-011C", "PROV-012D"])
    assert [row["provider_id"] for row in ranked] == ["PROV-011C"]                     # never ranked
    _, open_choice = _run(svc, "أحتاج مونتير لفيلم وثائقي في الرياض.")
    assert all("provider_type" not in row["constraint_checks"] for row in open_choice["recommendations"])
    assert open_choice["required_provider_type"] is None


def test_unrecorded_provider_type_is_unknown_not_hidden():
    path = new_db()
    _set(path, "UPDATE providers SET provider_type=NULL WHERE id='PROV-011C'")
    _, result = _run(_service(_editing(**FREELANCER), path), EDIT_FREELANCE)
    row = next(row for row in result["recommendations"] if row["provider_id"] == "PROV-011C")
    assert row["constraint_checks"]["provider_type"]["status"] == "unknown"


def test_provider_type_without_the_users_words_is_dropped_and_asked():
    svc = _service(_editing(required_provider_type="freelancer", required_provider_type_quote="فريلانسر"))
    proposal = svc.analyze_project({"description": "أحتاج مونتاج لفيلم وثائقي في الرياض."})
    assert proposal["required_provider_type"] is None
    assert proposal["clarifying_question"]


def test_user_can_remove_the_constraint_at_review():
    svc = _service(_editing(**FREELANCER))
    proposal = svc.analyze_project({"description": EDIT_FREELANCE})
    confirmed = svc.confirm_requirements(proposal["project_id"], {
        "requirements": [{"code": "film.editing", "state": "confirmed"}], "required_provider_type": None})
    assert confirmed["required_provider_type"] is None
    try:
        svc.confirm_requirements(proposal["project_id"], {
            "requirements": [{"code": "film.editing", "state": "confirmed"}], "required_provider_type": "person"})
    except ApiError as error:
        assert (error.status, error.code) == (422, "invalid_input")
    else:
        raise AssertionError("an unknown provider type must be rejected")


# ---------------------------------------------------------------- R01 unmapped requests
MARKETING = "أحتاج مونتاج وتسويق لفيلم وثائقي في الرياض."


def test_unmapped_request_survives_confirmation_matching_and_retrieval():
    svc = _service(_editing(unmapped_requirements=["تسويق"]))
    proposal = svc.analyze_project({"description": MARKETING})
    assert proposal["unmapped_requirements"] == ["تسويق"]
    assert svc.repo.get_project(proposal["project_id"])["unmapped_requirements"] == [
        {"text": "تسويق", "status": "open"}]
    try:
        svc.confirm_requirements(proposal["project_id"], {
            "requirements": [{"code": "film.editing", "state": "confirmed"}]})
    except ApiError as error:
        assert (error.status, error.code, error.details) == (409, "unmapped_requirements_pending", ["تسويق"])
    else:
        raise AssertionError("confirmation must not drop an out-of-catalog request silently")
    svc.confirm_requirements(proposal["project_id"], {
        "requirements": [{"code": "film.editing", "state": "confirmed"}],
        "unmapped_decision": "search_supported_only"})
    result = svc.run_match(proposal["project_id"])
    kept = [{"text": "تسويق", "status": "not_searched"}]
    assert result["unmapped_requirements"] == kept
    assert svc.get_run(result["run_id"])["result"]["unmapped_requirements"] == kept
    assert svc.repo.get_project(proposal["project_id"])["unmapped_requirements"] == kept


def test_clarifying_question_is_stored_with_the_project():
    svc = _service(_editing(clarifying_question="هل المونتاج للنسخة القصيرة أم الكاملة؟"))
    proposal = svc.analyze_project({"description": "أحتاج مونتاج لفيلم وثائقي في الرياض."})
    stored = svc.repo.get_project(proposal["project_id"])
    assert stored["clarifying_question"] == "هل المونتاج للنسخة القصيرة أم الكاملة؟"


# ---------------------------------------------------------------- R03 city coverage


def test_provider_without_coverage_data_is_not_excluded():
    svc = _service(_editing())
    proposal = svc.analyze_project({"description": "أحتاج مونتاج لفيلم وثائقي في الرياض."})
    svc.confirm_requirements(proposal["project_id"], {"requirements": [{"code": "film.editing", "state": "confirmed"}]})
    path = svc.db_path
    _set(path, "UPDATE projects_portfolio SET project_type='documentary' WHERE id='PF-012D-01'")
    # PROV-012D is based in Jeddah and declares Jeddah only: an explicit list that omits Riyadh.
    assert "PROV-012D" not in _search(path, proposal["project_id"])
    # Without any coverage list the same provider stays a candidate with an open city check.
    _set(path, "DELETE FROM areas_service_provider WHERE provider_id='PROV-012D'")
    assert "PROV-012D" in _search(path, proposal["project_id"])
