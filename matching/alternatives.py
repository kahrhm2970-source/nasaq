"""Alternatives = a provider that differs in ONE explained aspect. Never padding.
Hard constraints (failed) are never relaxed; independent specialists need user approval."""
from __future__ import annotations

from .ranking import evaluate_provider
from .retrieval import resolve_filters

STRATEGIES = ("other_city", "partial_scope", "independent_specialists")


def search_alternatives_impl(repo, project_id: str, strategy: str, service_codes=None, level=None,
                             exclude_ids=None, user_approved_split: bool = False,
                             policy: str = "documentary_v1") -> list:
    if strategy not in STRATEGIES:
        raise ValueError(f"strategy must be one of {STRATEGIES}")
    f = resolve_filters(repo, {"project_id": project_id, "service_codes": service_codes, "level": level})
    required, project, excl = f["service_codes"], f["project"], set(exclude_ids or [])
    out = []

    def ev(p, req, target=None):
        return evaluate_provider(repo, p, project, req, f["level"], f["project_type"], policy, target)

    def add(row, note, strat):
        row = dict(row, strategy=strat, role="alternative", difference_note=note)
        out.append(row)

    if strategy == "independent_specialists":
        if not user_approved_split or f["level"] != "level_project":
            return []       # different execution model requires the user's approval
        for code in required:
            for p in repo.list_providers():
                if p["id"] in excl or code not in p["services"] or p["model_delivery"] == "end_to_end":
                    continue
                r = ev(p, [code], code)
                hard = ("city", "provider_type")
                if r["refs_evidence"] and not any(
                        r["constraint_checks"].get(name, {}).get("status") == "failed" for name in hard):
                    add(r, f"متخصص مستقل للخدمة {code} فقط (نموذج تنفيذ مختلف وافق عليه المستخدم)", strategy)
        return out

    for p in repo.list_providers():
        if p["id"] in excl:
            continue
        r = ev(p, required)
        failed = [k for k, v in r["constraint_checks"].items() if v["status"] == "failed"]
        if failed:
            continue                                  # never relax hard constraints
        if strategy == "other_city":
            if (p.get("city") != project.get("city") and project.get("city") in p.get("cities_served", [])
                    and not r["gap_service_codes"]):
                add(r, f"مقرها في {p['city']} وتعلن خدمة {project['city']}؛ الترتيبات والتكاليف غير مؤكدة", strategy)
        elif strategy == "partial_scope":
            if r["covered_service_codes"] and r["gap_service_codes"]:
                add(r, "تغطي جزءاً من النطاق؛ الفجوات: " + ", ".join(r["gap_service_codes"]), strategy)
    out.sort(key=lambda r: (-(r["technical_fit_score"] or 0), r["provider_id"]))
    return out
