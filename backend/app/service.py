"""Business logic (framework-independent so it is testable without FastAPI)."""
from __future__ import annotations

import json
import math
import uuid
from typing import Callable, Optional

from agent.analyzer import Analysis, KeywordAnalyzer
from agent.runtime import AgentRuntime
from agent.schemas import Requirement
from matching.agent_adapters import build_registry

from .contracts.adapter import to_contract
from .contracts.validators import validate_match_result
from .db.database import session, utc_now
from .db.sqlite_repository import SqliteRepository

MAX_DESCRIPTION = 2000
REQ_STATES = ("proposed", "confirmed", "completed")
MODES = ("level_project", "level_service")
CITY_KEYWORDS = {"الرياض": "Riyadh", "جدة": "Jeddah", "الدمام": "Dammam"}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details

    def to_dict(self) -> dict:
        err = {"code": self.code, "message": self.message}
        if self.details is not None:
            err["details"] = self.details
        return {"error": err}


class StoredAnalyzer:
    """Feeds the agent the requirements the USER already confirmed (no re-analysis)."""
    def __init__(self, requirements: list, mode: str):
        self.requirements, self.mode = requirements, mode

    def analyze(self, text: str) -> Analysis:
        return Analysis(self.requirements, self.mode, None)


def _opt_number(body: dict, key: str, integer: bool = False):
    v = body.get(key)
    if v is None:
        return None
    ok = isinstance(v, int) if integer else isinstance(v, (int, float))
    if (isinstance(v, bool) or not ok or v < 0
            or (isinstance(v, float) and not math.isfinite(v))
            or (isinstance(v, int) and v > 2**63 - 1)):
        raise ApiError(422, "invalid_input", f"{key} must be a non-negative {'integer' if integer else 'number'}")
    return v


class MatchingService:
    def __init__(self, db_path: str, registry_factory: Optional[Callable] = None, analyzer=None):
        self.db_path = db_path
        self.repo = SqliteRepository(db_path)
        self.registry_factory = registry_factory or (lambda repo: build_registry(repo))
        self.analyzer = analyzer or KeywordAnalyzer()

    # ------------------------------------------------------------------ analyze
    def analyze_project(self, body: dict) -> dict:
        if not isinstance(body, dict):
            raise ApiError(422, "invalid_input", "body must be a JSON object")
        desc = body.get("description")
        if not isinstance(desc, str) or not desc.strip():
            raise ApiError(422, "invalid_input", "description is required")
        desc = desc.strip()
        if len(desc) > MAX_DESCRIPTION:
            raise ApiError(422, "invalid_input", f"description exceeds {MAX_DESCRIPTION} characters")
        city = body.get("city")
        if city is not None and (not isinstance(city, str) or not city.strip() or len(city) > 60):
            raise ApiError(422, "invalid_input", "city must be a non-empty string (max 60)")
        city = city.strip() if city else next((v for k, v in CITY_KEYWORDS.items() if k in desc), None)
        budget = _opt_number(body, "budget_sar")
        deadline = _opt_number(body, "deadline_days", integer=True)
        start = _opt_number(body, "start_in_days", integer=True)

        analysis = self.analyzer.analyze(desc)
        project_id = f"PRJ-{uuid.uuid4().hex[:8].upper()}"
        with session(self.db_path) as conn:
            known = {r["code"] for r in conn.execute("SELECT code FROM services")}
            bad = [r.code for r in analysis.requirements if r.code not in known]
            if bad:
                raise ApiError(422, "unknown_service_code", "analyzer produced codes outside the catalog", bad)
            ptype = analysis.project_type
            conn.execute(
                "INSERT INTO projects(id,description_ar,project_type,tags_type_project,city,budget_sar,"
                "deadline_days,start_in_days,mode_matching,created_at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (project_id, desc, ptype, json.dumps([ptype] if ptype else []), city, budget,
                 deadline, start, analysis.mode_matching, utc_now()))
            conn.executemany(
                "INSERT INTO requirements_project(project_id,service_code,origin,state,note) VALUES (?,?,?,?,?)",
                [(project_id, r.code, r.origin, r.state, r.note) for r in analysis.requirements])
        return {"project_id": project_id, "project_type": ptype, "city": city,
                "mode_matching": analysis.mode_matching,
                "requirements": [r.to_dict() for r in analysis.requirements],
                "clarifying_question": analysis.clarifying_question,
                "needs_confirmation": True}

    # ------------------------------------------------------------------ confirm
    def confirm_requirements(self, project_id: str, body: dict) -> dict:
        project = self._project(project_id)
        reqs = body.get("requirements") if isinstance(body, dict) else None
        if not isinstance(reqs, list) or not reqs:
            raise ApiError(422, "invalid_input", "requirements must be a non-empty list")
        mode = body.get("mode_matching", project["mode_matching"])
        if mode is not None and mode not in MODES:
            raise ApiError(422, "invalid_input", f"mode_matching must be one of {MODES}")
        catalog, seen, old = set(self.repo.catalog_codes()), set(), {r["code"]: r for r in project["requirements"]}
        rows = []
        for r in reqs:
            code, state = (r.get("code"), r.get("state")) if isinstance(r, dict) else (None, None)
            if not isinstance(code, str) or code not in catalog:
                raise ApiError(422, "unknown_service_code", f"service code not in catalog: {code}")
            if state not in REQ_STATES:
                raise ApiError(422, "invalid_state", f"state must be one of {REQ_STATES}", {"code": code})
            if code in seen:
                raise ApiError(422, "invalid_input", f"duplicate requirement: {code}")
            seen.add(code)
            prev = old.get(code, {})
            rows.append((project_id, code, prev.get("origin", "explicit"), state, prev.get("note", "")))
        with session(self.db_path) as conn:
            conn.execute("DELETE FROM requirements_project WHERE project_id=?", (project_id,))
            conn.executemany("INSERT INTO requirements_project(project_id,service_code,origin,state,note) "
                             "VALUES (?,?,?,?,?)", rows)
            conn.execute("UPDATE projects SET mode_matching=? WHERE id=?", (mode, project_id))
        p = self.repo.get_project(project_id)
        return {"project_id": project_id, "mode_matching": p["mode_matching"], "requirements": p["requirements"]}

    # ------------------------------------------------------------------ match
    def run_match(self, project_id: str) -> dict:
        project = self._project(project_id)
        confirmed = [r for r in project["requirements"] if r["state"] == "confirmed"]
        if not confirmed:
            raise ApiError(409, "requirements_not_confirmed", "confirm at least one requirement first")
        if project["mode_matching"] is None:
            raise ApiError(409, "mode_not_set", "mode_matching must be set when confirming requirements")

        run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
        with session(self.db_path) as conn:
            conn.execute("INSERT INTO runs_matching(run_id,project_id,status_run,mode_matching,started_at) "
                         "VALUES (?,?,?,?,?)", (run_id, project_id, "running", project["mode_matching"], utc_now()))

        reqs = [Requirement(r["code"], r["origin"], r["state"], r["note"]) for r in project["requirements"]]
        try:
            registry = self.registry_factory(self.repo)
            runtime = AgentRuntime(registry, analyzer=StoredAnalyzer(reqs, project["mode_matching"]))
            result = runtime.run(project["description_ar"], confirm=lambda rs, m: rs, project_id=project_id)
            contract = to_contract(result, project_id, registry.is_simulated)
            contract["run_id"] = run_id
            for e in contract["events"]:
                e["run_id"] = run_id
        except Exception as exc:                      # never fabricate a result
            self._fail(run_id, "agent_failed", f"{type(exc).__name__}: {exc}")
            raise ApiError(500, "agent_failed", "the agent run failed", {"run_id": run_id})

        errors = validate_match_result(contract, self.repo)
        if errors:
            self._fail(run_id, "contract_validation_failed", errors)
            raise ApiError(500, "contract_validation_failed", "result does not satisfy the contract",
                           {"run_id": run_id, "errors": errors})
        self._persist(run_id, contract)
        return contract

    def _fail(self, run_id: str, code: str, detail) -> None:
        with session(self.db_path) as conn:
            conn.execute("UPDATE runs_matching SET status_run='failed', finished_at=?, error_json=? WHERE run_id=?",
                         (utc_now(), json.dumps({"code": code, "detail": detail}, ensure_ascii=False), run_id))

    def _persist(self, run_id: str, c: dict) -> None:
        summary = {"confirmed_requirements": c["confirmed_requirements"],
                   "constraints_and_evidence": c["constraints_and_evidence"]}
        with session(self.db_path) as conn:
            conn.executemany(
                "INSERT INTO events_agent VALUES (?,?,?,?,?,?,?,?,?)",
                [(run_id, e["sequence"], e["event_type"], e["tool_name"], e["summary_ar"],
                  e["reason_summary_ar"], e["status"], int(e["is_simulated"]), e["timestamp"])
                 for e in c["events"]])
            conn.executemany(
                "INSERT INTO results_matching VALUES (?,?,?,?,?,?,?)",
                [(run_id, i, r["provider_id"], r["recommendation_type"], r["target_service_code"],
                  r["technical_fit_score"], json.dumps(r, ensure_ascii=False))
                 for i, r in enumerate(c["recommendations"], start=1)])
            conn.execute(
                "UPDATE runs_matching SET status_run=?, mode_matching=?, finished_at=?, stop_reason_ar=?, "
                "is_simulated=?, summary_json=? WHERE run_id=?",
                (c["status_run"], c["mode_matching"], utc_now(), c["stop_reason_ar"],
                 int(c["is_simulated"]), json.dumps(summary, ensure_ascii=False), run_id))

    # ------------------------------------------------------------------ read
    def get_run(self, run_id: str) -> dict:
        with session(self.db_path) as conn:
            run = conn.execute("SELECT * FROM runs_matching WHERE run_id=?", (run_id,)).fetchone()
            if run is None:
                raise ApiError(404, "run_not_found", f"unknown run_id: {run_id}")
            events = [dict(e, is_simulated=bool(e["is_simulated"])) for e in conn.execute(
                "SELECT * FROM events_agent WHERE run_id=? ORDER BY sequence", (run_id,))]
            recs = [json.loads(r["payload_json"]) for r in conn.execute(
                "SELECT payload_json FROM results_matching WHERE run_id=? ORDER BY rank_order", (run_id,))]
        run = dict(run)
        base = {"run_id": run_id, "project_id": run["project_id"], "status_run": run["status_run"],
                "mode_matching": run["mode_matching"], "events": events}
        if run["status_run"] == "running":
            return {**base, "result": None}          # never present a partial run as final
        if run["status_run"] == "failed" and run["error_json"]:
            return {**base, "result": None, "error": json.loads(run["error_json"])}
        summary = json.loads(run["summary_json"] or "{}")
        return {**base, "result": {
            "contract_version": "1.1", "run_id": run_id, "project_id": run["project_id"],
            "status_run": run["status_run"], "mode_matching": run["mode_matching"],
            "confirmed_requirements": summary.get("confirmed_requirements", []),
            "recommendations": recs,
            "constraints_and_evidence": summary.get("constraints_and_evidence", []),
            "stop_reason_ar": run["stop_reason_ar"], "events": events,
            "is_simulated": bool(run["is_simulated"])}}

    def _project(self, project_id: str) -> dict:
        try:
            return self.repo.get_project(project_id)
        except KeyError:
            raise ApiError(404, "project_not_found", f"unknown project_id: {project_id}")
