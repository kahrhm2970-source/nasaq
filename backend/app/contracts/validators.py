"""Logical contract checks the JSON Schema alone cannot express (guide section 7).
Returns a list of error strings; empty list == valid."""
from __future__ import annotations

FINAL_STATUSES = ("completed", "partial_results", "no_suitable_match", "needs_input", "failed")
MODES = ("level_project", "level_service")
CONSTRAINTS = ("budget", "availability", "city", "deadline")
CHECK_STATUSES = ("met", "failed", "unknown")
EVENT_FIELDS = ("run_id", "sequence", "event_type", "tool_name", "summary_ar",
                "reason_summary_ar", "status", "is_simulated", "timestamp")


def validate_match_result(c: dict, repo) -> list:
    errs = []
    if c.get("status_run") not in FINAL_STATUSES:
        errs.append(f"status_run invalid: {c.get('status_run')}")
    if c.get("mode_matching") not in MODES + (None,):
        errs.append("mode_matching invalid")
    recs = c.get("recommendations", [])
    primaries = [r for r in recs if r.get("recommendation_type") == "primary"]
    if len(primaries) > 1:
        errs.append("more than one primary recommendation")
    if c.get("status_run") == "completed" and len(primaries) != 1:
        errs.append("completed run must have exactly one primary")
    if c.get("status_run") in ("no_suitable_match", "needs_input", "failed") and primaries:
        errs.append(f"{c['status_run']} run must not contain a primary")

    active = [r["service_code"] for r in c.get("confirmed_requirements", []) if r["state"] == "confirmed"]
    for i, r in enumerate(recs):
        tag = f"recommendations[{i}]({r.get('provider_id')})"
        if r.get("recommendation_type") not in ("primary", "alternative"):
            errs.append(f"{tag}: recommendation_type invalid")
        if not isinstance(r.get("is_simulated"), bool):
            errs.append(f"{tag}: is_simulated must be bool")
        try:
            repo.get_provider(r["provider_id"])
        except KeyError:
            errs.append(f"{tag}: provider not in database (never invent providers)")
            continue
        checks = r.get("constraint_checks") or {}
        if set(checks) != set(CONSTRAINTS) or any(
                v.get("status") not in CHECK_STATUSES for v in checks.values()):
            errs.append(f"{tag}: constraint_checks must contain {CONSTRAINTS} with met/failed/unknown")
        else:
            if checks["budget"]["status"] == "unknown" and r.get("price") != "unknown":
                errs.append(f"{tag}: unknown budget must stay price='unknown'")
            if checks["availability"]["status"] == "unknown" and r.get("availability") != "unknown":
                errs.append(f"{tag}: unknown availability must stay availability='unknown'")
        owned = {e["id"] for e in repo.portfolio_for(r["provider_id"])}
        bad = [x for x in r.get("refs_evidence", []) if x not in owned]
        if bad:
            errs.append(f"{tag}: refs_evidence not owned by this provider: {bad}")
        if r.get("recommendation_type") == "primary":
            if r.get("gap_service_codes"):
                errs.append(f"{tag}: primary must not have service gaps")
            if any(v.get("status") == "failed" for v in checks.values()):
                errs.append(f"{tag}: primary must not have a failed constraint")
        if c.get("mode_matching") == "level_service":
            if r.get("target_service_code") not in active:
                errs.append(f"{tag}: level_service needs target_service_code among confirmed services")
        for ref_code in r.get("covered_service_codes", []):
            if ref_code not in repo.catalog_codes():
                errs.append(f"{tag}: unknown service code {ref_code}")

    events = c.get("events", [])
    for i, e in enumerate(events):
        missing = [f for f in EVENT_FIELDS if f not in e]
        if missing:
            errs.append(f"events[{i}] missing {missing}")
        elif not isinstance(e["is_simulated"], bool):
            errs.append(f"events[{i}] is_simulated must be bool")
    if [e.get("sequence") for e in events] != list(range(1, len(events) + 1)):
        errs.append("event sequence must be 1..n")
    return errs
