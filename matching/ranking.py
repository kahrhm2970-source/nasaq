"""Fixed, inspectable ranking policy. Technical fit is separate from price/availability.

Weights are DESIGN ASSUMPTIONS for testing, not market-proven criteria.
  documentary_v1 (from the guide): coverage .35 / portfolio .30 / delivery .25 / city .10
  exhibition_v1: coverage .40 / portfolio .25 / delivery .25 / city .10   (our assumption)

Components (each 0..1):
  coverage  = |services provider declares ∩ required| / |required|
  portfolio = share of required services backed by an OWNED portfolio entry of the project type
  delivery  = level_project only: 1.0 if an owned same-type entry shows end_to_end delivery of ALL
              required services; 0.5 if declared end_to_end and covers all but no such evidence; else 0
  city      = 1.0 base city matches, 0.5 declared coverage only, else 0
level_service drops `delivery` and renormalizes the remaining weights.
Primary eligibility requires no failed constraint, full coverage, and relevant portfolio evidence.
Project-level matching additionally requires integrated delivery evidence.
"""
from __future__ import annotations

from .filtering import check_constraints, has_failed
from .retrieval import matching_portfolio

POLICIES = {
    "documentary_v1": {"coverage": 0.35, "portfolio": 0.30, "delivery": 0.25, "city": 0.10},
    "exhibition_v1": {"coverage": 0.40, "portfolio": 0.25, "delivery": 0.25, "city": 0.10},
}


def evaluate_provider(repo, provider: dict, project: dict, required: list, level: str,
                      project_type: str, policy: str, target: str = None) -> dict:
    if policy not in POLICIES:
        raise ValueError(f"policy must be one of {sorted(POLICIES)}")
    pid = provider["id"]
    declared = set(provider["services"])
    covered = [c for c in required if c in declared]
    gaps = [c for c in required if c not in declared]
    entries = matching_portfolio(repo, pid, project_type, required)
    evidenced = {c for e in entries for c in e["services"] if c in required}
    integrated = [e for e in entries
                  if e["delivery"] == "end_to_end" and set(required) <= set(e["services"])]
    checks = check_constraints(provider, project)

    coverage = len(covered) / len(required) if required else 0.0
    portfolio = len(evidenced) / len(required) if required else 0.0
    if integrated:
        delivery = 1.0
    elif provider["model_delivery"] == "end_to_end" and not gaps:
        delivery = 0.5
    else:
        delivery = 0.0
    if checks["city"]["status"] == "met":
        city = 1.0 if provider.get("city") == project.get("city") else 0.5
    else:
        city = 0.0

    w = dict(POLICIES[policy])
    comps = {"coverage": coverage, "portfolio": portfolio, "delivery": delivery, "city": city}
    if level == "level_service":
        w.pop("delivery"); comps.pop("delivery")
        total = sum(w.values())
        w = {k: v / total for k, v in w.items()}
    score = round(sum(w[k] * comps[k] for k in w), 4) if required else None

    eligible = (not has_failed(checks) and not gaps and bool(required)
                and (bool(evidenced) if level == "level_service" else bool(integrated)))

    reasons, tradeoffs = [], []
    for c in covered:
        reasons.append(f"يقدّم الخدمة {c} حسب ملف الجهة")
    for e in entries:
        reasons.append(f"عمل سابق {e['id']} من نوع {project_type} يغطي: {', '.join(sorted(set(e['services']) & set(required)))}")
    for e in integrated:
        reasons.append(f"{e['id']} يوثّق تنفيذاً متكاملاً لنطاق مماثل")
    if checks["city"]["status"] == "met":
        reasons.append(checks["city"]["note"])
    if gaps:
        tradeoffs.append("خدمات غير مغطاة: " + ", ".join(gaps))
    if level == "level_project" and not integrated and not gaps:
        tradeoffs.append("لا يوجد عمل سابق من نوع المشروع يثبت تنفيذاً متكاملاً")
    if level == "level_service" and not evidenced and not gaps:
        tradeoffs.append("لا يوجد عمل سابق من نوع المشروع يثبت تقديم هذه الخدمة")
    for name, chk in checks.items():
        if chk["status"] in ("unknown", "failed"):
            tradeoffs.append(f"{name}: {chk['status']} — {chk['note']}")

    return {
        "provider_id": pid, "name": provider["name"],
        "target_service_code": target or (required[0] if len(required) == 1 else None),
        "covered_service_codes": covered, "gap_service_codes": gaps,
        "constraint_checks": checks, "technical_fit_score": score,
        "score_breakdown": {k: round(comps[k], 4) for k in comps}, "policy": policy,
        "reasons": reasons, "tradeoffs": tradeoffs,
        "refs_evidence": [e["id"] for e in entries],
        "eligible_primary": eligible,
    }


def rank_candidates_impl(repo, project_id: str, candidate_ids: list, policy: str,
                         service_codes=None, level=None) -> list:
    from .retrieval import resolve_filters
    f = resolve_filters(repo, {"project_id": project_id, "service_codes": service_codes, "level": level})
    required, project, rows = f["service_codes"], f["project"], []
    for pid in candidate_ids:
        p = repo.get_provider(pid)           # ValueError/KeyError on invalid ids
        if f["level"] == "level_project":
            rows.append(evaluate_provider(repo, p, project, required, "level_project",
                                          f["project_type"], policy))
        else:
            covered = [c for c in required if c in p["services"]] or required[:1]
            for code in covered:
                rows.append(evaluate_provider(repo, p, project, [code], "level_service",
                                              f["project_type"], policy, target=code))
    rows.sort(key=lambda r: (not r["eligible_primary"], -(r["technical_fit_score"] or 0),
                             r["provider_id"], r["target_service_code"] or ""))
    return rows
