"""Retrieval only: returns candidates + evidence ids. NO scoring here and NO
automatic re-search; the agent decides which mode to call."""
from __future__ import annotations

from nasaq_contract.project_types import normalize_project_type

from .repository import active_service_codes

SEARCH_MODES = ("tag_only", "portfolio_and_capabilities")

# Explicit, reviewable equivalences between project-type labels used by different sources.
# A work of another sector is NEVER treated as matching evidence automatically.
PROJECT_TYPE_EQUIVALENTS = {
    "exhibition": {"museum_exhibition"},
    "museum_exhibition": {"exhibition"},
    "film": {"short_film", "feature_film"},
    "short_film": {"film"},
    "feature_film": {"film"},
}


def related_project_types(project_type) -> set:
    if not project_type:
        return set()
    # Projects stored before normalisation may still hold a variant such as film.documentary.
    project_type = normalize_project_type(project_type) or project_type
    return {project_type} | PROJECT_TYPE_EQUIVALENTS.get(project_type, set())


def resolve_filters(repo, filters: dict) -> dict:
    project = repo.get_project(filters["project_id"]) if filters.get("project_id") else {}
    level = filters.get("level") or project.get("mode_matching")
    if level not in ("level_project", "level_service"):
        raise ValueError("level must be level_project or level_service")
    tags = set(filters.get("tags") or project.get("tags_type_project", []))
    return {
        "project": project,
        "level": level,
        "service_codes": list(filters.get("service_codes") or active_service_codes(project)),
        "project_type": filters.get("project_type") or project.get("project_type"),
        "tags": sorted(set().union(*(related_project_types(tag) for tag in tags)) if tags else set()),
    }


def matching_portfolio(repo, provider_id: str, project_type: str, codes) -> list:
    """Owned works of the same (or explicitly equivalent) project type that list a required code.
    Works without service codes never qualify as evidence."""
    types = related_project_types(project_type)
    return [e for e in repo.portfolio_for(provider_id)
            if e["project_type"] in types and set(e["services"]) & set(codes)]


def search_providers_impl(repo, filters: dict, search_mode: str) -> list:
    if search_mode not in SEARCH_MODES:
        raise ValueError(f"search_mode must be one of {SEARCH_MODES}")
    f = resolve_filters(repo, filters)
    required, rows = f["service_codes"], []
    if not required:
        return rows

    for p in repo.list_providers():
        if f["level"] == "level_project":
            row = _project_row(repo, p, f, search_mode)
            if row:
                rows.append(row)
        else:
            rows.extend(_service_rows(repo, p, f, search_mode))
    return rows


def _project_row(repo, p, f, mode):
    required = f["service_codes"]
    if mode == "tag_only":
        # tags + delivery model + declared services (location is a soft constraint)
        if not (set(f["tags"]) & set(p["tags"])) or p["model_delivery"] != "end_to_end":
            return None
        matched = [c for c in required if c in p["services"]]
        if not matched:
            return None
        supporting = []
    else:
        supporting = [e["id"] for e in matching_portfolio(repo, p["id"], f["project_type"], required)]
        if not supporting:
            return None
        evidenced = set(p["services"])
        for e in matching_portfolio(repo, p["id"], f["project_type"], required):
            evidenced |= set(e["services"])
        matched = [c for c in required if c in evidenced]
    return {"provider_id": p["id"], "search_mode": mode, "level": "level_project",
            "matched_service_codes": matched, "ids_portfolio_supporting": supporting,
            "gaps_potential": [c for c in required if c not in matched]}


def _service_rows(repo, p, f, mode):
    rows = []
    for code in f["service_codes"]:
        if mode == "tag_only":
            if code not in p["services"] or not (set(f["tags"]) & set(p["tags"])):
                continue
            supporting = []
        else:
            supporting = [e["id"] for e in matching_portfolio(repo, p["id"], f["project_type"], [code])]
            if not supporting:
                continue
        rows.append({"provider_id": p["id"], "search_mode": mode, "level": "level_service",
                     "code_service_target": code, "matched_service_codes": [code],
                     "ids_portfolio_supporting": supporting, "gaps_potential": []})
    return rows
