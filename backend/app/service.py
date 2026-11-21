"""Business logic (framework-independent so it is testable without FastAPI)."""
from __future__ import annotations

import json
import math
import os
import uuid
from typing import Callable, Optional

from agent.analyzer import Analysis, KeywordAnalyzer
from agent.model import ModelError
from agent.service import AgentService, DELIVERY_MODES
from agent.runtime import AgentRuntime
from agent.schemas import Requirement
from matching.agent_adapters import build_registry
from matching.filtering import check_constraints
from matching.sqlite_tools import ALIASES, ENGINE_MODES, MatchingTools, constraint_context

from .contracts.adapter import from_agent_service, to_contract, validate_agent_result
from .contracts.validators import validate_match_result
from .db.database import session, utc_now
from .db.sqlite_repository import SqliteRepository

MAX_DESCRIPTION = 2000
REQ_STATES = ("proposed", "confirmed", "completed", "excluded", "conditional")
INACTIVE_SCOPE = {"excluded", "conditional"}
MODES = ("level_project", "level_service")
DELIVERY_BY_MODE = {ENGINE_MODES[mode]: preference for preference, mode in DELIVERY_MODES.items()}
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
    def __init__(self, db_path: str, registry_factory: Optional[Callable] = None, analyzer=None, agent_service: AgentService | None = None):
        self.db_path = db_path
        self.is_synthetic_demo = "demo" in os.path.basename(db_path)
        self.repo = SqliteRepository(db_path)
        self.registry_factory = registry_factory or (lambda repo: build_registry(repo))
        self.analyzer = analyzer or KeywordAnalyzer()
        self.agent_service = agent_service
        if self.agent_service is None and analyzer is None and registry_factory is None and os.getenv("OPENAI_API_KEY"):
            self.agent_service = AgentService()

    @staticmethod
    def _storage_codes(codes) -> dict:
        mapping = {ALIASES.get(code, code): code for code in codes}
        mapping.update({code: code for code in codes if code not in ALIASES})
        return mapping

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
        city = city.strip() if city else None
        budget = _opt_number(body, "budget_sar")
        deadline = _opt_number(body, "deadline_days", integer=True)
        start = _opt_number(body, "start_in_days", integer=True)
        start_month = duration_minutes = None
        project_type_label = None

        project_id = f"PRJ-{uuid.uuid4().hex[:8].upper()}"
        labels, unmapped = {}, []
        if self.agent_service:
            try:
                proposal = self.agent_service.analyze_project({"id": project_id, "description_ar": desc})
            except ModelError as exc:
                raise ApiError(502, "agent_analysis_failed", str(exc)) from exc
            ptype = proposal["project_type"]
            project_type_label = proposal.get("project_type_label_ar")
            question = proposal["clarifying_question"]
            mode = ENGINE_MODES.get(DELIVERY_MODES.get(proposal["delivery_preference"]))
            city = city or proposal["city"]
            if budget is None:
                budget = _opt_number(proposal, "budget_sar")
            if deadline is None:
                deadline = _opt_number(proposal, "deadline_days", integer=True)
            if start is None:
                start = _opt_number(proposal, "start_in_days", integer=True)
                start_month = proposal["start_month"] if start is None else None
            duration_minutes = proposal.get("duration_minutes")
            labels = self.agent_service.catalog
            unmapped = proposal.get("unmapped_requirements", [])
            requirements = [Requirement(r["service_code"], r["source"], r["state"], r["note"], r.get("evidence_quote"))
                            for r in proposal["requirements"]]
        else:
            analysis = self.analyzer.analyze(desc)
            ptype, question, mode = analysis.project_type, analysis.clarifying_question, analysis.mode_matching
            requirements = analysis.requirements
            city = city or next((v for k, v in CITY_KEYWORDS.items() if k in desc), None)

        with session(self.db_path) as conn:
            known = {r["code"] for r in conn.execute("SELECT code FROM services")}
            storage_codes = self._storage_codes(known)
            if self.agent_service:
                missing = {r.code for r in requirements if r.code not in storage_codes}
                conn.executemany("INSERT OR IGNORE INTO services(code, label_ar) VALUES (?,?)",
                                 [(code, labels[code]) for code in sorted(missing)])
                known.update(missing)
                requirements = [Requirement(storage_codes.get(r.code, r.code), r.origin, r.state, r.note, r.evidence_quote)
                                for r in requirements]
            bad = [r.code for r in requirements if r.code not in known]
            if bad:
                raise ApiError(422, "unknown_service_code", "analyzer produced codes outside the catalog", bad)
            conn.execute(
                "INSERT INTO projects(id,description_ar,project_type,tags_type_project,city,budget_sar,"
                "deadline_days,start_in_days,start_month,mode_matching,created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (project_id, desc, ptype, json.dumps([ptype] if ptype else []), city, budget,
                 deadline, start, start_month, mode, utc_now()))
            conn.executemany(
                "INSERT INTO requirements_project(project_id,service_code,origin,state,note,evidence_quote) VALUES (?,?,?,?,?,?)",
                [(project_id, r.code, r.origin, r.state, r.note, r.evidence_quote) for r in requirements])
        return {"project_id": project_id, "project_type": ptype,
                "project_type_label_ar": project_type_label, "city": city,
                "budget_sar": budget, "deadline_days": deadline, "start_in_days": start,
                "start_month": start_month, "duration_minutes": duration_minutes, "mode_matching": mode,
                "requirements": [r.to_dict() for r in requirements],
                "clarifying_question": question, "unmapped_requirements": unmapped, "needs_confirmation": True}

    # ------------------------------------------------------------------ confirm
    def confirm_requirements(self, project_id: str, body: dict) -> dict:
        project = self._project(project_id)
        reqs = body.get("requirements") if isinstance(body, dict) else None
        if not isinstance(reqs, list) or not reqs:
            raise ApiError(422, "invalid_input", "requirements must be a non-empty list")
        mode = body.get("mode_matching", project["mode_matching"])
        if mode is not None and mode not in MODES:
            raise ApiError(422, "invalid_input", f"mode_matching must be one of {MODES}")
        project_type = project["project_type"]
        if self.agent_service and "project_type" in body:
            project_type = body["project_type"]
            if not isinstance(project_type, str) or not project_type.strip():
                raise ApiError(422, "invalid_input", "project_type must be a non-empty string")
            project_type = project_type.strip()
        catalog, seen, old = set(self.repo.catalog_codes()), set(), {r["code"]: r for r in project["requirements"]}
        rows = []
        normalized_codes = self._storage_codes(catalog)
        for r in reqs:
            code, state = (r.get("code"), r.get("state")) if isinstance(r, dict) else (None, None)
            if self.agent_service and isinstance(code, str):
                code = normalized_codes.get(ALIASES.get(code, code), code)
            if not isinstance(code, str) or code not in catalog:
                raise ApiError(422, "unknown_service_code", f"service code not in catalog: {code}")
            if (self.agent_service and code not in old
                    and ALIASES.get(code, code) not in self.agent_service.catalog):
                raise ApiError(422, "unknown_service_code", f"service code not supported by the agent: {code}")
            if state not in REQ_STATES:
                raise ApiError(422, "invalid_state", f"state must be one of {REQ_STATES}", {"code": code})
            if code in seen:
                raise ApiError(422, "invalid_input", f"duplicate requirement: {code}")
            seen.add(code)
            prev = old.get(code, {})
            if prev.get("state") in INACTIVE_SCOPE and state != prev["state"]:
                raise ApiError(422, "inactive_requirement", "clarify the project scope before activating this requirement")
            rows.append((project_id, code, prev.get("origin", "explicit"), state, prev.get("note", ""),
                         prev.get("evidence_quote")))
        rows.extend((project_id, code, prev["origin"], prev["state"], prev["note"], prev.get("evidence_quote"))
                    for code, prev in old.items() if code not in seen and prev["state"] in INACTIVE_SCOPE)
        with session(self.db_path) as conn:
            conn.execute("DELETE FROM requirements_project WHERE project_id=?", (project_id,))
            conn.executemany("INSERT INTO requirements_project(project_id,service_code,origin,state,note,evidence_quote) "
                             "VALUES (?,?,?,?,?,?)", rows)
            tags = project["tags_type_project"] if project_type == project["project_type"] else [project_type]
            conn.execute("UPDATE projects SET mode_matching=?, project_type=?, tags_type_project=? WHERE id=?",
                         (mode, project_type, json.dumps(tags), project_id))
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

        try:
            canonical_codes = {ALIASES.get(r["code"], r["code"]) for r in project["requirements"]}
            if self.agent_service and canonical_codes <= self.agent_service.catalog.keys():
                comparison_project = constraint_context(project)
                requirements = {
                    ALIASES.get(r["code"], r["code"]): {
                        "service_code": ALIASES.get(r["code"], r["code"]), "source": r["origin"],
                        "state": r["state"], "note": r["note"],
                    } for r in project["requirements"]
                }
                agent_project = dict(project, confirmation_status="confirmed",
                                     delivery_preference=DELIVERY_BY_MODE[project["mode_matching"]],
                                     requirements=list(requirements.values()))
                result = self.agent_service.run_matching(agent_project, MatchingTools(self.db_path), run_id)
                errors = validate_agent_result(result, self.repo, self.agent_service.catalog)
                storage_codes = self._storage_codes(self.repo.catalog_codes())
                contract = from_agent_service(result, self.agent_service.model.is_simulated, storage_codes)
            else:
                comparison_project = project
                reqs = [Requirement(r["code"], r["origin"], r["state"], r["note"])
                        for r in project["requirements"]]
                registry = self.registry_factory(self.repo)
                runtime = AgentRuntime(registry, analyzer=StoredAnalyzer(reqs, project["mode_matching"]))
                result = runtime.run(project["description_ar"], confirm=lambda rs, m: rs, project_id=project_id)
                contract = to_contract(result, project_id, is_simulated=True)
                contract["run_id"] = run_id
                for event in contract["events"]:
                    event["run_id"] = run_id
                errors = validate_match_result(contract, self.repo)

            if errors:
                self._fail(run_id, "contract_validation_failed", errors)
                raise ApiError(500, "contract_validation_failed", "result does not satisfy the contract",
                               {"run_id": run_id, "errors": errors})
            contract["is_synthetic_demo"] = self.is_synthetic_demo
            for recommendation in contract["recommendations"]:
                provider_id = recommendation["provider_id"]
                provider = self.repo.get_provider(provider_id)
                for name, evaluation in check_constraints(provider, comparison_project).items():
                    check = recommendation["constraint_checks"].get(name)
                    if check and check["status"] == evaluation["status"]:
                        check["note"] = evaluation["note"]
                evidence_ids = set(recommendation["refs_evidence"])
                recommendation["portfolio_evidence"] = [
                    {"id": item["id"], "title": item["title"], "year": item["year"],
                     "delivery": item["delivery"], "service_codes": item["services"]}
                    for item in self.repo.portfolio_for(provider_id) if item["id"] in evidence_ids
                ]
                recommendation["constraint_values"] = {
                    "budget_sar": project["budget_sar"] if contract["mode_matching"] == "level_project" else None,
                    "minimum_price_sar": provider["price_min_sar"],
                    "start_in_days": project["start_in_days"], "start_month": project.get("start_month"),
                    "available_from_days": provider["available_from_days"],
                    "deadline_days": project["deadline_days"], "lead_time_days": provider["lead_time_days"],
                    "project_city": project["city"], "provider_city": provider["city"],
                }
            self._persist(run_id, contract)
        except ApiError:
            raise
        except Exception as exc:
            self._fail(run_id, "agent_failed", type(exc).__name__)
            raise ApiError(500, "agent_failed", "the agent run failed", {"run_id": run_id}) from exc
        return contract

    def _fail(self, run_id: str, code: str, detail) -> None:
        with session(self.db_path) as conn:
            conn.execute("UPDATE runs_matching SET status_run='failed', finished_at=?, error_json=? WHERE run_id=?",
                         (utc_now(), json.dumps({"code": code, "detail": detail}, ensure_ascii=False), run_id))

    def _persist(self, run_id: str, c: dict) -> None:
        summary = {"is_synthetic_demo": c["is_synthetic_demo"],
                   "confirmed_requirements": c["confirmed_requirements"],
                   "constraints_and_evidence": c["constraints_and_evidence"]}
        with session(self.db_path) as conn:
            conn.executemany(
                "INSERT INTO events_agent VALUES (?,?,?,?,?,?,?,?,?)",
                [(run_id, e["sequence"], e["event_type"], e["tool_name"], e["summary_ar"],
                  e["reason_summary_ar"], e["status"], int(e["is_simulated"]), e["timestamp"] or "")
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
            events = [dict(e, is_simulated=bool(e["is_simulated"]), timestamp=e["timestamp"] or None) for e in conn.execute(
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
            "is_simulated": bool(run["is_simulated"]),
            "is_synthetic_demo": summary.get("is_synthetic_demo", self.is_synthetic_demo)}}

    def _project(self, project_id: str) -> dict:
        try:
            return self.repo.get_project(project_id)
        except KeyError:
            raise ApiError(404, "project_not_found", f"unknown project_id: {project_id}")
