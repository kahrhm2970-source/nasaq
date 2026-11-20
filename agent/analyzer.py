"""Analysis stage. KeywordAnalyzer is an offline stub; swap with an LLM
analyzer that returns the same `Analysis` using Structured Output."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from .schemas import Requirement


@dataclass
class Analysis:
    requirements: list = field(default_factory=list)
    mode_matching: Optional[str] = None
    clarifying_question: Optional[str] = None


class KeywordAnalyzer:
    def analyze(self, text: str) -> Analysis:
        reqs = []
        wants_editing = "مونتير" in text or "مونتاج" in text
        if "فيلم" in text and not (wants_editing and "شركة" not in text):
            reqs.append(Requirement("production.film", "explicit", "proposed"))
        if "سيناريو" in text:
            ready = "جاهز" in text
            reqs.append(Requirement("scriptwriting.film",
                                    "explicit" if ready else "inferred",
                                    "completed" if ready else "proposed",
                                    "السيناريو جاهز" if ready else ""))
        elif "فيلم" in text and not wants_editing:
            reqs.append(Requirement("scriptwriting.film", "inferred", "proposed"))
        if wants_editing:
            reqs.append(Requirement("editing.film", "explicit", "proposed"))

        if "شركة" in text or "جهة واحدة" in text:
            mode = "level_project"
        elif wants_editing:
            mode = "level_service"
        else:
            mode = None
        question = None
        if not reqs:
            question = "ما نوع المشروع والخدمة المطلوبة؟"
        elif mode is None:
            question = "هل تريد جهة واحدة تتولى المشروع كاملاً أم متخصصين منفصلين لكل خدمة؟"
        return Analysis(reqs, mode, question)
