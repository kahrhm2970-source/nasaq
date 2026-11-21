"""Single place that maps the agent's MatchResult to the response shape.

IMPORTANT: shared/contracts/contract_v1_1.schema.json was not available when this was written.
Field names below follow the guides (target_service_code, constraint_checks, recommendation_type,
status_run, is_simulated ...). If the frozen schema differs, change ONLY this file + validators.py."""
from __future__ import annotations

CONTRACT_VERSION = "1.1"


def recommendation_to_contract(rec, is_simulated: bool) -> dict:
    d = rec.details or {}
    return {
        "recommendation_type": rec.role,
        "provider_id": rec.provider_id,
        "name": rec.name,
        "target_service_code": d.get("target_service_code"),
        "covered_service_codes": d.get("covered_service_codes", []),
        "gap_service_codes": d.get("gap_service_codes", []),
        "constraint_checks": d.get("constraint_checks", {}),
        "technical_fit_score": d.get("technical_fit_score"),
        "reasons": d.get("reasons", []),
        "tradeoffs": d.get("tradeoffs", []),
        "refs_evidence": d.get("refs_evidence", []),
        "difference_note": rec.difference_note,
        "availability": rec.availability,
        "price": rec.price,
        "is_simulated": is_simulated,
    }


def to_contract(result, project_id: str, is_simulated: bool) -> dict:
    return {
        "contract_version": CONTRACT_VERSION,
        "run_id": result.run_id,
        "project_id": project_id,
        "status_run": result.status,
        "mode_matching": result.mode_matching,
        "confirmed_requirements": [
            {"service_code": r.code, "origin": r.origin, "state": r.state, "note": r.note}
            for r in result.confirmed_requirements],
        "recommendations": [recommendation_to_contract(r, is_simulated) for r in result.recommendations],
        "constraints_and_evidence": list(result.constraints_and_evidence),
        "stop_reason_ar": result.stop_reason_ar,
        "events": [e.to_dict() for e in result.events],
        "is_simulated": is_simulated or any(e.is_simulated for e in result.events),
    }


def from_agent_service(result: dict, is_simulated: bool, code_for_storage: dict) -> dict:
    """Map the validated agent result to the existing HTTP and persistence shape."""
    from matching.sqlite_tools import ENGINE_MODES

    def code(value):
        return code_for_storage.get(value, value)

    recommendations = []
    for row in result["recommendations"]:
        checks = row["constraint_checks"]
        recommendations.append({
            "provider_id": row["provider_id"], "name": row["provider_name"],
            "recommendation_type": row["recommendation_type"],
            "target_service_code": code(row["target_service_code"]),
            "covered_service_codes": [code(value) for value in row["covered_service_codes"]],
            "gap_service_codes": [code(value) for value in row["gap_service_codes"]],
            "technical_fit_score": row["technical_fit_score"] / 100,
            "score_criteria": row.get("score_criteria", []),
            "constraint_checks": {name: {"status": state, "note": ""}
                                  for name, state in checks.items()},
            "reasons": row["reasons"], "tradeoffs": row["tradeoffs"],
            "refs_evidence": row["evidence_refs"],
            "difference_note": row["tradeoffs"][0] if row["recommendation_type"] == "alternative" else None,
            "availability": checks["availability"], "price": checks["budget"],
            "is_simulated": is_simulated,
        })
    return {
        "contract_version": result["contract_version"],
        "run_id": result["run_id"], "project_id": result["project_id"],
        "status_run": result["run_status"], "mode_matching": ENGINE_MODES[result["matching_mode"]],
        "confirmed_requirements": [
            {"service_code": code(row["service_code"]), "origin": row["source"],
             "state": row["state"], "note": row["note"]}
            for row in result["requirements"] if row["state"] == "confirmed"
        ],
        "recommendations": recommendations, "constraints_and_evidence": [],
        "stop_reason_ar": result["stop_reason_ar"], "events": result["agent_events"],
        "is_simulated": is_simulated,
    }


def validate_agent_result(result: dict, repo, catalog: dict) -> list[str]:
    from matching.sqlite_tools import ALIASES
    from nasaq_contract.validation import validate_match_result

    providers, portfolios = {}, {}
    services = set(catalog) | {ALIASES.get(code, code) for code in repo.catalog_codes()}
    for provider_id in {row["provider_id"] for row in result["recommendations"]}:
        provider = repo.get_provider(provider_id)
        entries = repo.portfolio_for(provider_id)
        providers[provider_id] = {
            "id": provider_id, "portfolio_ids": [entry["id"] for entry in entries],
            "service_codes": [ALIASES.get(code, code) for code in provider["services"]],
            "is_synthetic_demo": True,
        }
        for entry in entries:
            portfolios[entry["id"]] = {
                **entry, "is_synthetic_demo": True,
                "service_codes": [ALIASES.get(code, code) for code in entry["services"]],
            }
    return [f"{issue.path}: {issue.message}" for issue in validate_match_result(
        result, service_codes=services, providers=providers, portfolios=portfolios)]
