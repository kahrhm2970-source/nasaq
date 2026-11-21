"""Schemas based on Contract v1.1 (dependency-free dataclasses)."""
from __future__ import annotations

from dataclasses import dataclass, field, asdict
from datetime import datetime, timezone
from typing import Any, Optional

ALLOWED_TOOLS = frozenset({
    "context_project_get", "catalog_service_get", "providers_search",
    "provider_inspect", "candidates_rank", "alternatives_search",
})
FORBIDDEN_TOOLS = frozenset({
    "send_email", "contact_provider", "negotiate",
    "make_booking", "sign_contract", "pay",
})
RUN_STATUSES = ("completed", "partial_results", "no_suitable_match", "needs_input", "failed")
MODES = ("level_project", "level_service")


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class Requirement:
    code: str                      # service code from the catalog
    origin: str = "explicit"       # explicit | inferred
    state: str = "proposed"        # proposed | confirmed | completed | excluded | conditional
    note: str = ""
    evidence_quote: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ToolResult:
    tool: str
    ok: bool
    data: Any = None
    error: Optional[str] = None
    duration_ms: int = 0


@dataclass
class AgentEvent:
    run_id: str
    sequence: int
    event_type: str                # analyze | await_confirmation | plan | tool_call | evaluate | failed_tool | finish
    tool_name: Optional[str]
    summary_ar: str
    reason_summary_ar: str
    status: str                    # success | failed | waiting
    is_simulated: bool
    timestamp: Optional[str] = field(default_factory=utc_now)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class Recommendation:
    role: str                      # primary | alternative
    provider_id: str
    name: str
    score: Optional[float] = None
    evidence: list = field(default_factory=list)
    availability: str = "unknown"
    price: str = "unknown"
    difference_note: str = ""
    details: dict = field(default_factory=dict)   # full engine row (constraint_checks, refs_evidence, ...)

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class MatchResult:
    run_id: str
    status: str
    mode_matching: Optional[str]
    confirmed_requirements: list
    recommendations: list
    constraints_and_evidence: list
    stop_reason_ar: str
    events: list

    def to_dict(self) -> dict:
        return {
            "run_id": self.run_id,
            "status": self.status,
            "mode_matching": self.mode_matching,
            "confirmed_requirements": [r.to_dict() for r in self.confirmed_requirements],
            "recommendations": [r.to_dict() for r in self.recommendations],
            "constraints_and_evidence": self.constraints_and_evidence,
            "stop_reason_ar": self.stop_reason_ar,
            "events": [e.to_dict() for e in self.events],
        }


@dataclass
class RunLimits:
    """Experimental limits (adjustable; not official hackathon rules)."""
    max_tool_calls: int = 8
    max_search_revisions: int = 2
    tool_timeout_s: float = 10.0
    min_candidates: int = 1
    max_inspect: int = 3
    weak_score: float = 0.4


@dataclass
class Action:
    tool: Optional[str]            # None => finish
    args: dict = field(default_factory=dict)
    reason_ar: str = ""
    finish_status: Optional[str] = None
    meta: dict = field(default_factory=dict)

    @classmethod
    def finish(cls, status: str, reason_ar: str) -> "Action":
        return cls(tool=None, reason_ar=reason_ar, finish_status=status)


@dataclass
class AgentState:
    project_text: str
    project_id: str = "P-001"
    mode_matching: Optional[str] = None
    requirements: list = field(default_factory=list)
    context: Optional[dict] = None
    catalog: Optional[dict] = None
    search_attempts: list = field(default_factory=list)
    candidates: dict = field(default_factory=dict)      # provider_id -> summary
    inspected: dict = field(default_factory=dict)       # provider_id -> profile
    inspect_failed: set = field(default_factory=set)
    ranked: list = field(default_factory=list)
    ranked_done: bool = False
    alternatives: list = field(default_factory=list)
    alternatives_searched: bool = False
    failures: dict = field(default_factory=dict)        # tool -> count
    calls: int = 0
    last_result: Optional[ToolResult] = None

    def active_codes(self) -> list:
        return [r.code for r in self.requirements if r.state == "confirmed"]
