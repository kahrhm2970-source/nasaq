"""Business logic (framework-independent so it is testable without FastAPI).

The product path uses the LLM agent only. There is no rule-based fallback: without a configured
model the API answers 503 agent_not_configured, and model failures are reported as errors or as a
persisted `failed` run. Offline tests inject a fake model explicitly via `agent_service=`.
"""
from __future__ import annotations

import json
import logging
import math
import os
import uuid

from agent.model import ModelError, ModelNotConfigured
from agent.service import AgentService
from matching.filtering import check_constraints
from matching.sqlite_tools import MatchingTools, constraint_context
from nasaq_contract import catalog as service_catalog
from nasaq_contract.cities import normalize_city
from nasaq_contract.project_types import normalize_project_type

from .contracts.adapter import CONTRACT_VERSION, from_agent_service, validate_agent_result
from .db.database import session, utc_now
from .db.sqlite_repository import SqliteRepository

MAX_DESCRIPTION = 2000
REQ_STATES = ("proposed", "confirmed", "completed", "excluded", "conditional")
INACTIVE_SCOPE = {"excluded", "conditional"}
PROVIDER_TYPES = ("freelancer", "company")
# Requests outside the service catalog stay part of the stored scope. "open" until the user decides at
# confirmation; "not_searched" records the user's explicit decision to match only the supported services.
UNMAPPED_OPEN, UNMAPPED_NOT_SEARCHED = "open", "not_searched"
log = logging.getLogger("nasaq.service")


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, details=None):
        super().__init__(message)
        self.status, self.code, self.message, self.details = status, code, message, details

    def to_dict(self) -> dict:
        err = {"code": self.code, "message": self.message}
        if self.details is not None:
            err["details"] = self.details
        return {"error": err}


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
    def __init__(self, db_path: str, agent_service: AgentService | None = None):
        self.db_path = db_path
        self.repo = SqliteRepository(db_path)
        # None = create the live agent lazily on first use (needs OPENAI_API_KEY).
        self.agent_service = agent_service

    # ------------------------------------------------------------------ agent
    def agent_status(self) -> dict:
        if self.agent_service is not None:
            return {"ready": True, "simulated": bool(self.agent_service.model.is_simulated)}
        return {"ready": bool(os.getenv("OPENAI_API_KEY")), "simulated": False}

    def _agent(self) -> AgentService:
        if self.agent_service is None:
            try:
                self.agent_service = AgentService()
            except ModelNotConfigured as exc:
                # ModelNotConfigured messages name the setting only, never the key's value.
                raise ApiError(503, "agent_not_configured",
                               f"the AI agent is not configured on this server: {exc}") from exc
        return self.agent_service

    @staticmethod
    def catalog() -> dict:
        return {"catalog_version": service_catalog.version(), "services": service_catalog.services()}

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
        city = normalize_city(city)
        budget = _opt_number(body, "budget_sar")
        deadline = _opt_number(body, "deadline_days", integer=True)
        start = _opt_number(body, "start_in_days", integer=True)
        start_month = None

        agent = self._agent()
        project_id = f"PRJ-{uuid.uuid4().hex[:8].upper()}"
        try:
            proposal = agent.analyze_project({"id": project_id, "description_ar": desc})
        except ModelError as exc:
            # The message is already key-free; the user's description is never logged.
            log.warning("analysis failed for %s: %s", project_id, exc)
            raise ApiError(502, "agent_analysis_failed",
                           "the AI agent could not analyze the project; please retry") from exc
        city = city or proposal["city"]
        if budget is None:
            budget = _opt_number(proposal, "budget_sar")
        if deadline is None:
            deadline = _opt_number(proposal, "deadline_days", integer=True)
        if start is None:
            start = _opt_number(proposal, "start_in_days", integer=True)
            start_month = proposal["start_month"] if start is None else None
        ptype = proposal["project_type"]
        preference = proposal.get("user_delivery_preference")
        requirements = [{"code": r["service_code"], "origin": r["source"], "state": r["state"],
                         "note": r["note"], "evidence_quote": r.get("evidence_quote")}
                        for r in proposal["requirements"]]
        unmapped = [{"text": text, "status": UNMAPPED_OPEN} for text in proposal.get("unmapped_requirements", [])]
        provider_type = proposal.get("required_provider_type")
        provider_type_quote = proposal.get("required_provider_type_quote") if provider_type else None

        with session(self.db_path) as conn:
            known = {r["code"] for r in conn.execute(
                "SELECT code FROM services WHERE status IN ('approved','proposed_extension')")}
            missing = sorted({r["code"] for r in requirements} - known)
            if missing:  # the catalog is seeded by migration; never insert codes from model output
                raise ApiError(500, "catalog_out_of_sync", "database catalog is missing canonical codes", missing)
            conn.execute(
                "INSERT INTO projects(id,description_ar,project_type,tags_type_project,city,budget_sar,"
                "deadline_days,start_in_days,start_month,mode_matching,user_delivery_preference,"
                "required_provider_type,required_provider_type_quote,unmapped_requirements_json,"
                "clarifying_question,created_at) VALUES (?,?,?,?,?,?,?,?,?,NULL,?,?,?,?,?,?)",
                (project_id, desc, ptype, json.dumps([ptype] if ptype else []), city, budget,
                 deadline, start, start_month, preference, provider_type, provider_type_quote,
                 json.dumps(unmapped, ensure_ascii=False), proposal["clarifying_question"], utc_now()))
            conn.executemany(
                "INSERT INTO requirements_project(project_id,service_code,origin,state,note,evidence_quote) VALUES (?,?,?,?,?,?)",
                [(project_id, r["code"], r["origin"], r["state"], r["note"], r["evidence_quote"]) for r in requirements])
        return {"project_id": project_id, "project_type": ptype,
                "project_type_label_ar": proposal.get("project_type_label_ar"), "city": city,
                "budget_sar": budget, "deadline_days": deadline, "start_in_days": start,
                "start_month": start_month, "duration_minutes": proposal.get("duration_minutes"),
                "user_delivery_preference": preference,
                "required_provider_type": provider_type,
                "required_provider_type_quote": provider_type_quote,
                "requirements": requirements,
                "clarifying_question": proposal["clarifying_question"],
                "unmapped_requirements": [item["text"] for item in unmapped],
                "needs_confirmation": True}

    # ------------------------------------------------------------------ confirm
    def confirm_requirements(self, project_id: str, body: dict) -> dict:
        project = self._project(project_id)
        reqs = body.get("requirements") if isinstance(body, dict) else None
        if not isinstance(reqs, list) or not reqs:
            raise ApiError(422, "invalid_input", "requirements must be a non-empty list")
        if "mode_matching" in body:
            raise ApiError(422, "mode_not_user_selectable",
                           "the matching strategy is chosen by the agent; state a preference in the description instead")
        provider_type, provider_type_quote = project["required_provider_type"], project["required_provider_type_quote"]
        if "required_provider_type" in body:
            if body["required_provider_type"] not in PROVIDER_TYPES + (None,):
                raise ApiError(422, "invalid_input", "required_provider_type must be freelancer, company or null")
            if body["required_provider_type"] != provider_type:
                provider_type, provider_type_quote = body["required_provider_type"], None   # set at review
        project_type = project["project_type"]
        if "project_type" in body:
            project_type = body["project_type"]
            if not isinstance(project_type, str) or not project_type.strip() or len(project_type) > 60:
                raise ApiError(422, "invalid_input", "project_type must be a non-empty string")
            project_type = normalize_project_type(project_type)
            if project_type is None:
                raise ApiError(422, "invalid_input", "project_type must be a project-type code")
        stored, matchable = set(self.repo.catalog_codes()), service_catalog.labels()
        seen, old = set(), {r["code"]: r for r in project["requirements"]}
        rows = []
        for r in reqs:
            code, state = (r.get("code"), r.get("state")) if isinstance(r, dict) else (None, None)
            if not isinstance(code, str) or code not in stored or (code not in old and code not in matchable):
                raise ApiError(422, "unknown_service_code", f"service code not in catalog: {code}")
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
        unmapped = project["unmapped_requirements"]
        if any(item["status"] == UNMAPPED_OPEN for item in unmapped):
            # Out-of-catalog requests are never dropped silently: the user decides explicitly.
            if body.get("unmapped_decision") != "search_supported_only":
                raise ApiError(409, "unmapped_requirements_pending",
                               "some requests are outside the service catalog: confirm matching the supported "
                               "services only (unmapped_decision='search_supported_only') or revise the description",
                               [item["text"] for item in unmapped])
            unmapped = [dict(item, status=UNMAPPED_NOT_SEARCHED) for item in unmapped]
        with session(self.db_path) as conn:
            conn.execute("DELETE FROM requirements_project WHERE project_id=?", (project_id,))
            conn.executemany("INSERT INTO requirements_project(project_id,service_code,origin,state,note,evidence_quote) "
                             "VALUES (?,?,?,?,?,?)", rows)
            tags = project["tags_type_project"] if project_type == project["project_type"] else [project_type]
            conn.execute("UPDATE projects SET project_type=?, tags_type_project=?, required_provider_type=?, "
                         "required_provider_type_quote=?, unmapped_requirements_json=? WHERE id=?",
                         (project_type, json.dumps(tags), provider_type, provider_type_quote,
                          json.dumps(unmapped, ensure_ascii=False), project_id))
        p = self.repo.get_project(project_id)
        return {"project_id": project_id, "project_type": p["project_type"],
                "user_delivery_preference": p.get("user_delivery_preference"),
                "required_provider_type": p["required_provider_type"],
                "unmapped_requirements": p["unmapped_requirements"], "requirements": p["requirements"]}

    # ------------------------------------------------------------------ match
    def run_match(self, project_id: str) -> dict:
        project = self._project(project_id)
        confirmed = [r for r in project["requirements"] if r["state"] == "confirmed"]
        if not confirmed:
            raise ApiError(409, "requirements_not_confirmed", "confirm at least one requirement first")
        matchable = service_catalog.labels()
        legacy = sorted({r["code"] for r in project["requirements"]} - matchable.keys())
        if legacy:
            raise ApiError(409, "legacy_service_code",
                           "this project uses legacy synthetic codes that the agent does not match", legacy)
        agent = self._agent()        # 503 before any run is created

        run_id = f"RUN-{uuid.uuid4().hex[:8].upper()}"
        with session(self.db_path) as conn:
            conn.execute("INSERT INTO runs_matching(run_id,project_id,status_run,mode_matching,started_at) "
                         "VALUES (?,?,?,NULL,?)", (run_id, project_id, "running", utc_now()))
        try:
            agent_project = dict(project, confirmation_status="confirmed", requirements=[
                {"service_code": r["code"], "source": r["origin"], "state": r["state"], "note": r["note"]}
                for r in project["requirements"]])
            result = agent.run_matching(agent_project, MatchingTools(self.db_path), run_id)
            errors = validate_agent_result(result, self.repo, matchable)
            if errors:
                self._fail(run_id, "contract_validation_failed", errors)
                raise ApiError(500, "contract_validation_failed", "result does not satisfy the contract",
                               {"run_id": run_id, "errors": errors})
            contract = from_agent_service(result, agent.model.is_simulated)
            contract.update(self._scope_facts(project))
            comparison_project = constraint_context(project)
            for recommendation in contract["recommendations"]:
                self._enrich(recommendation, project, comparison_project, contract["mode_matching"])
            self._persist(run_id, contract)
        except ApiError:
            raise
        except Exception as exc:
            log.warning("matching run %s failed: %s", run_id, type(exc).__name__)
            self._fail(run_id, "agent_failed", type(exc).__name__)
            raise ApiError(500, "agent_failed", "the agent run failed", {"run_id": run_id}) from exc
        return contract

    @staticmethod
    def _scope_facts(project: dict) -> dict:
        """What the stored scope contains beyond the matched services, so a result never hides it."""
        return {"unmapped_requirements": [dict(item) for item in project.get("unmapped_requirements", [])],
                "required_provider_type": project.get("required_provider_type"),
                "clarifying_question": project.get("clarifying_question")}

    def _enrich(self, recommendation: dict, project: dict, comparison_project: dict, mode) -> None:
        provider_id = recommendation["provider_id"]
        provider = self.repo.get_provider(provider_id)
        for name, evaluation in check_constraints(provider, comparison_project).items():
            check = recommendation["constraint_checks"].get(name)
            if check and check["status"] == evaluation["status"]:
                check["note"] = evaluation["note"]
        evidence_ids = set(recommendation["refs_evidence"])
        recommendation["portfolio_evidence"] = [
            {"id": item["id"], "title": item["title"], "year": item["year"], "delivery": item["delivery"],
             "service_codes": item["services"], "scope_ar": item.get("scope_ar"),
             "is_synthetic_demo": bool(item.get("is_synthetic_demo", 1)),
             "source_url": item.get("source_url"), "verification": item.get("verification")}
            for item in self.repo.portfolio_for(provider_id) if item["id"] in evidence_ids
        ]
        recommendation["constraint_values"] = {
            "budget_sar": project["budget_sar"] if mode == "level_project" else None,
            "minimum_price_sar": provider["price_min_sar"], "price_status": provider.get("price_status"),
            "start_in_days": project["start_in_days"], "start_month": project.get("start_month"),
            "available_from_days": provider["available_from_days"],
            "availability_status": provider.get("availability_status"),
            "deadline_days": project["deadline_days"], "lead_time_days": provider["lead_time_days"],
            "project_city": project["city"], "provider_city": provider["city"],
            "required_provider_type": project.get("required_provider_type"),
            "provider_type": provider.get("provider_type"),
        }

    def _fail(self, run_id: str, code: str, detail) -> None:
        with session(self.db_path) as conn:
            conn.execute("UPDATE runs_matching SET status_run='failed', finished_at=?, error_json=? WHERE run_id=?",
                         (utc_now(), json.dumps({"code": code, "detail": detail}, ensure_ascii=False), run_id))

    def _persist(self, run_id: str, c: dict) -> None:
        summary = {"is_synthetic_demo": c["is_synthetic_demo"], "strategy": c.get("strategy"),
                   "confirmed_requirements": c["confirmed_requirements"],
                   "constraints_and_evidence": c["constraints_and_evidence"],
                   "unmapped_requirements": c.get("unmapped_requirements", []),
                   "required_provider_type": c.get("required_provider_type"),
                   "clarifying_question": c.get("clarifying_question")}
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
            "contract_version": CONTRACT_VERSION, "run_id": run_id, "project_id": run["project_id"],
            "status_run": run["status_run"], "mode_matching": run["mode_matching"],
            "strategy": summary.get("strategy"),
            "confirmed_requirements": summary.get("confirmed_requirements", []),
            "recommendations": recs,
            "constraints_and_evidence": summary.get("constraints_and_evidence", []),
            "unmapped_requirements": summary.get("unmapped_requirements", []),
            "required_provider_type": summary.get("required_provider_type"),
            "clarifying_question": summary.get("clarifying_question"),
            "stop_reason_ar": run["stop_reason_ar"], "events": events,
            "is_simulated": bool(run["is_simulated"]),
            "is_synthetic_demo": summary.get("is_synthetic_demo", False)}}

    def _project(self, project_id: str) -> dict:
        try:
            return self.repo.get_project(project_id)
        except KeyError:
            raise ApiError(404, "project_not_found", f"unknown project_id: {project_id}")
