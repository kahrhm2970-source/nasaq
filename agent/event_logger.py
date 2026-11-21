"""Appends real AgentEvents (in memory + optional JSONL file)."""
from __future__ import annotations

import json
import os
from typing import Optional

from .schemas import AgentEvent


class EventLogger:
    def __init__(self, run_id: str, is_simulated: bool, path: Optional[str] = None):
        self.run_id = run_id
        self.is_simulated = is_simulated
        self.path = path
        self.events: list = []
        self._seq = 0
        if path:
            os.makedirs(os.path.dirname(path) or ".", exist_ok=True)

    def log(self, event_type: str, summary_ar: str, reason_summary_ar: str = "",
            tool_name: Optional[str] = None, status: str = "success") -> AgentEvent:
        self._seq += 1
        ev = AgentEvent(
            run_id=self.run_id, sequence=self._seq, event_type=event_type,
            tool_name=tool_name, summary_ar=summary_ar,
            reason_summary_ar=reason_summary_ar, status=status,
            is_simulated=self.is_simulated,
        )
        if self.is_simulated:
            ev.timestamp = None
        self.events.append(ev)
        if self.path:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(ev.to_dict(), ensure_ascii=False) + "\n")
        return ev
