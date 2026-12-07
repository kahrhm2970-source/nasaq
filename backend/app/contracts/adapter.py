"""Single place that maps the agent's MatchResult to the HTTP/persistence shape.

There is no original JSON Schema in the repository; field semantics follow Contract_v1_1.pdf and
docs/DATA_CONTRACT.md (proposed v1.2 additions are listed there). Change ONLY this file
if the response shape changes; semantic checks live in nasaq_contract.validation."""
from __future__ import annotations

CONTRACT_VERSION = "1.2-proposed"   # v1.1 + agent strategy and per-record provenance (docs/DATA_CONTRACT.md)


def from_agent_service(result: dict, is_simulated: bool) -> dict:
    """Map the validated agent result to the existing HTTP and persistence shape."""
    from matching.sqlite_tools import ENGINE_MODES

    recommendations = []
    for row in result["recommendations"]:
        checks = row["constraint_checks"]
        recommendations.append({
            "provider_id": row["provider_id"], "name": row["provider_name"],
            "provider_type": row.get("provider_type"), "delivery_model": row.get("delivery_model"),
            "recommendation_type": row["recommendation_type"],
            "target_service_code": row["target_service_code"],
            "covered_service_codes": list(row["covered_service_codes"]),
            "gap_service_codes": list(row["gap_service_codes"]),
            "technical_fit_score": row["technical_fit_score"] / 100,
            "score_criteria": row.get("score_criteria", []),
            "constraint_checks": {name: {"status": state, "note": ""}
                                  for name, state in checks.items()},
            "reasons": row["reasons"], "tradeoffs": row["tradeoffs"],
            "refs_evidence": row["evidence_refs"],
            "difference_note": row["tradeoffs"][0] if row["recommendation_type"] == "alternative" else None,
            "availability": checks["availability"], "price": checks["budget"],
            "is_simulated": is_simulated,
            "is_synthetic_demo": row["is_synthetic_demo"], "data_source": row["data_source"],
            "source_url": row.get("source_url"), "verification": row.get("verification"),
        })
    return {
        "contract_version": result["contract_version"],
        "run_id": result["run_id"], "project_id": result["project_id"],
        "status_run": result["run_status"], "mode_matching": ENGINE_MODES.get(result["matching_mode"]),
        "strategy": result.get("strategy"),
        "confirmed_requirements": [
            {"service_code": row["service_code"], "origin": row["source"],
             "state": row["state"], "note": row["note"]}
            for row in result["requirements"] if row["state"] == "confirmed"
        ],
        "recommendations": recommendations, "constraints_and_evidence": [],
        "stop_reason_ar": result["stop_reason_ar"], "events": result["agent_events"],
        "is_simulated": is_simulated, "is_synthetic_demo": result["is_synthetic_demo"],
    }


def validate_agent_result(result: dict, repo, catalog: dict) -> list[str]:
    """Reference integrity of the agent result against the database (providers, owned evidence,
    canonical service codes). Synthetic and public-source records are both allowed, but each
    record's flag must match the database."""
    from nasaq_contract.validation import validate_match_result

    providers, portfolios, issues = {}, {}, []
    for row in result["recommendations"]:
        provider_id = row["provider_id"]
        provider = repo.get_provider(provider_id)
        if bool(provider.get("is_synthetic_demo", 1)) != row.get("is_synthetic_demo"):
            issues.append(f"recommendation {provider_id}: is_synthetic_demo differs from the database record")
        if provider_id in providers:
            continue
        entries = repo.portfolio_for(provider_id)
        providers[provider_id] = {
            "id": provider_id, "portfolio_ids": [entry["id"] for entry in entries],
            "service_codes": provider["services"],
            "is_synthetic_demo": bool(provider.get("is_synthetic_demo", 1)),
            "price_status": provider.get("price_status"),
            "availability_status": provider.get("availability_status"),
        }
        for entry in entries:
            portfolios[entry["id"]] = {**entry, "service_codes": entry["services"],
                                       "is_synthetic_demo": bool(entry.get("is_synthetic_demo", 1))}
    return issues + [f"{issue.path}: {issue.message}" for issue in validate_match_result(
        # Provider records may still list legacy synthetic codes, so references use every stored code;
        # the agent itself only accepts canonical catalog codes for requirements.
        result, service_codes=set(catalog) | set(repo.catalog_codes()), providers=providers,
        portfolios=portfolios, demo_only=False)]
