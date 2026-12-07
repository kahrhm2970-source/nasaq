"""Agent event record (Contract v1.1 AgentEvent)."""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Optional


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class AgentEvent:
    run_id: str
    sequence: int
    # plan | replan | tool_call | search_revised | evaluate | failed_tool | finish
    event_type: str
    tool_name: Optional[str]       # only tools that were actually executed or decided
    summary_ar: str
    reason_summary_ar: str         # short fixed summary; never the model's chain of thought
    status: str                    # completed | failed | waiting
    is_simulated: bool
    timestamp: Optional[str] = field(default_factory=utc_now)

    def to_dict(self) -> dict:
        return asdict(self)
