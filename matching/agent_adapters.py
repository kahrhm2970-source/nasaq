"""Plugs the real matching engine into the agent's 6-tool registry (is_simulated=False)."""
from __future__ import annotations

from agent.tool_registry import ToolRegistry
from .alternatives import search_alternatives_impl
from .ranking import rank_candidates_impl
from .repository import InMemoryRepository
from .retrieval import search_providers_impl
from .tools import inspect_provider_impl

MODE_MAP = {"only_tag": "tag_only", "capabilities_and_portfolio": "portfolio_and_capabilities"}
POLICY_BY_TYPE = {"documentary": "documentary_v1", "exhibition": "exhibition_v1"}


def build_registry(repo=None, timeout_s: float = 10.0) -> ToolRegistry:
    if repo is None:
        repo = InMemoryRepository.from_json()
    reg = ToolRegistry(is_simulated=False, timeout_s=timeout_s)

    def context_project_get(a):
        p = repo.get_project(a["project_id"])
        return {"description": p["description_ar"], "tags": p["tags_type_project"],
                "portfolio_terms": [p["project_type"]], "related_terms": []}

    def catalog_service_get(a):
        return {"services": repo.catalog_codes()}

    def providers_search(a):
        rows = search_providers_impl(repo,
            {"project_id": a["project_id"], "service_codes": a["service_codes"],
             "level": a["level"], "tags": a["tags"]}, MODE_MAP[a["mode_search"]])
        seen, out = set(), []
        for r in rows:
            if r["provider_id"] in seen:
                continue
            seen.add(r["provider_id"])
            out.append({"provider_id": r["provider_id"], "name": repo.get_provider(r["provider_id"])["name"],
                        "matched_on": r["matched_service_codes"] + r["ids_portfolio_supporting"]})
        return {"candidates": out}

    def provider_inspect(a):
        d = inspect_provider_impl(repo, a["provider_id"])
        d["provider_id"] = d["id"]
        d["availability"] = "unknown" if d["available_from_days"] is None else d["available_from_days"]
        d["price"] = "unknown" if d["price_min_sar"] is None else d["price_min_sar"]
        return d

    def candidates_rank(a):
        ptype = repo.get_project(a["project_id"])["project_type"]
        rows = rank_candidates_impl(repo, a["project_id"], a["candidate_ids"],
                                     POLICY_BY_TYPE.get(ptype, "documentary_v1"),
                                     a["service_codes"], a.get("level"))
        seen, ranked = set(), []
        for r in rows:
            if r["provider_id"] in seen:
                continue
            seen.add(r["provider_id"])
            c = r["constraint_checks"]
            ranked.append({"provider_id": r["provider_id"], "name": r["name"],
                           "score": r["technical_fit_score"] or 0.0, "evidence": r["reasons"],
                           "availability": "unknown" if c["availability"]["status"] == "unknown" else c["availability"]["status"],
                           "price": "unknown" if c["budget"]["status"] == "unknown" else c["budget"]["status"],
                           "eligible_primary": r["eligible_primary"],
                           "difference_note": "؛ ".join(r["tradeoffs"]),
                           "refs_evidence": r["refs_evidence"], "details": r})
        return {"ranked": ranked}

    def alternatives_search(a):
        alts, seen = [], set(a.get("exclude_ids", []))
        for strat in ("other_city", "partial_scope"):
            for r in search_alternatives_impl(repo, a["project_id"], strat, service_codes=a["service_codes"],
                                               level=a.get("level"), exclude_ids=list(seen)):
                if r["provider_id"] not in seen:
                    seen.add(r["provider_id"])
                    alts.append({"provider_id": r["provider_id"], "name": r["name"],
                                 "difference_note": r["difference_note"], "details": r})
        return {"alternatives": alts}

    for name, fn in [("context_project_get", context_project_get), ("catalog_service_get", catalog_service_get),
                     ("providers_search", providers_search), ("provider_inspect", provider_inspect),
                     ("candidates_rank", candidates_rank), ("alternatives_search", alternatives_search)]:
        reg.register(name, fn)
    return reg
