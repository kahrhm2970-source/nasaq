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
