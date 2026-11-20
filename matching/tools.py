"""Functions the agent calls (signatures per the guide). Works offline, no LLM."""
from __future__ import annotations

from typing import Literal, Optional

from .alternatives import search_alternatives_impl
from .ranking import rank_candidates_impl
from .repository import InMemoryRepository
from .retrieval import search_providers_impl

_repo: Optional[InMemoryRepository] = None


def configure(repo) -> None:
    global _repo
    _repo = repo


def get_repo():
    global _repo
    if _repo is None:
        _repo = InMemoryRepository.from_json()
    return _repo


def search_providers(filters: dict, search_mode: Literal["tag_only", "portfolio_and_capabilities"],
                     *, repo: Optional[InMemoryRepository] = None) -> list[dict]:
    """Retrieval only: provider_id, search_mode, matched_service_codes,
    ids_portfolio_supporting, gaps_potential (+ code_service_target at level_service)."""
    return search_providers_impl(repo if repo is not None else get_repo(), filters, search_mode)


def inspect_provider(provider_id: str, *, repo: Optional[InMemoryRepository] = None) -> dict:
    if repo is None:
        repo = get_repo()
    return inspect_provider_impl(repo, provider_id)


def inspect_provider_impl(repo, provider_id: str) -> dict:
    p = repo.get_provider(provider_id)
    unknown = [k for k in ("price_min_sar", "available_from_days", "lead_time_days") if p.get(k) is None]
    return {**p, "portfolio": [dict(e) for e in repo.portfolio_for(provider_id)], "unknown_fields": unknown}


def rank_candidates(project_id: str, candidate_ids: list[str], policy: str,
                    service_codes: Optional[list] = None, level: Optional[str] = None,
                    *, repo: Optional[InMemoryRepository] = None) -> list[dict]:
    return rank_candidates_impl(repo if repo is not None else get_repo(), project_id, candidate_ids, policy, service_codes, level)


def search_alternatives(project_id: str, strategy: str,
                        *, repo: Optional[InMemoryRepository] = None, **kw) -> list[dict]:
    return search_alternatives_impl(repo if repo is not None else get_repo(), project_id, strategy, **kw)
