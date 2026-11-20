"""Deterministic stub tools so the agent runs offline (is_simulated=True).

Scenarios:
  T04          first search (tags) is too narrow -> agent must re-search.
  T09          first search is enough -> agent must NOT re-search.
  EMPTY        no suitable provider -> safe stop with no_suitable_match.
  FAIL_SEARCH  tag search raises -> agent recovers with another mode.
"""
from __future__ import annotations

from .tool_registry import ToolRegistry

WEIGHTS = {"tag": 0.4, "portfolio": 0.6}   # fixed policy, not invented at runtime


def _providers(scenario: str) -> dict:
    tag_003f = ["documentary"] if scenario == "T09" else ["heritage_film"]
    return {
        "PROV-003F": {"name": "شركة تراث الرياض للإنتاج (تجريبية)", "tags": tag_003f,
                      "services": ["production.film"], "portfolio": ["documentary", "heritage"]},
        "PROV-007A": {"name": "استوديو نخلة للإنتاج (تجريبي)", "tags": ["drama"],
                      "services": ["production.film"], "portfolio": ["drama", "commercial"]},
        "PROV-011C": {"name": "مونتير تجريبي 011C", "tags": ["editing", "documentary"],
                      "services": ["editing.film"], "portfolio": ["documentary", "shorts"]},
    }


def build_stub_registry(scenario: str = "T04", timeout_s: float = 10.0) -> ToolRegistry:
    reg = ToolRegistry(is_simulated=True, timeout_s=timeout_s)
    providers = _providers(scenario)
    if scenario == "EMPTY":
        providers.pop("PROV-003F")

    def context_project_get(args):
        return {"description": "فيلم وثائقي عن التراث العمراني في الرياض",
                "tags": ["documentary"],
                "portfolio_terms": ["documentary", "heritage"],
                "related_terms": ["architecture"]}

    def catalog_service_get(args):
        return {"services": ["scriptwriting.film", "production.film", "editing.film"]}

    def providers_search(args):
        mode = args["mode_search"]
        if scenario == "FAIL_SEARCH" and mode == "only_tag":
            raise ConnectionError("search backend unavailable")
        tags, terms, codes = set(args["tags"]), set(args["portfolio_terms"]), set(args["service_codes"])
        out = []
        for pid, p in providers.items():
            if codes and not (codes & set(p["services"])):
                continue                       # hard constraint, never bypassed
            matched = [f"tag:{t}" for t in tags & set(p["tags"])]
            if mode == "capabilities_and_portfolio":
                matched += [f"portfolio:{t}" for t in terms & set(p["portfolio"])]
            if matched:
                out.append({"provider_id": pid, "name": p["name"], "matched_on": matched})
        return {"candidates": out}

    def provider_inspect(args):
        p = providers[args["provider_id"]]
        return {"provider_id": args["provider_id"], "name": p["name"], "tags": p["tags"],
                "services": p["services"], "portfolio": p["portfolio"],
                "availability": "unknown", "price": "unknown"}

    def candidates_rank(args):
        tags, terms = set(args["tags"]), set(args["portfolio_terms"])
        ranked = []
        for prof in args["profiles"]:
            tag_hit = 1.0 if tags & set(prof["tags"]) else 0.0
            port_hit = len(terms & set(prof["portfolio"])) / len(terms) if terms else 0.0
            score = round(WEIGHTS["tag"] * tag_hit + WEIGHTS["portfolio"] * port_hit, 2)
            evidence = [f"وسم: {t}" for t in tags & set(prof["tags"])]
            evidence += [f"عمل سابق: {t}" for t in sorted(terms & set(prof["portfolio"]))]
            ranked.append({"provider_id": prof["provider_id"], "name": prof["name"],
                           "score": score, "evidence": evidence,
                           "availability": prof["availability"], "price": prof["price"]})
        ranked.sort(key=lambda r: r["score"], reverse=True)
        return {"ranked": ranked}

    def alternatives_search(args):
        codes, excl = set(args["service_codes"]), set(args["exclude_ids"])
        terms = set(args["portfolio_terms"])
        alts = []
        for pid, p in providers.items():
            if pid in excl or not (codes & set(p["services"])):
                continue
            missing = sorted(terms - set(p["portfolio"]))
            alts.append({"provider_id": pid, "name": p["name"],
                         "difference_note": "يطابق الخدمة لكن ينقصه: " + "، ".join(missing)})
        return {"alternatives": alts}

    for name, fn in [("context_project_get", context_project_get),
                     ("catalog_service_get", catalog_service_get),
                     ("providers_search", providers_search),
                     ("provider_inspect", provider_inspect),
                     ("candidates_rank", candidates_rank),
                     ("alternatives_search", alternatives_search)]:
        reg.register(name, fn)
    return reg
