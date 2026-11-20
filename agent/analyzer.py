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
    project_type: Optional[str] = None


class KeywordAnalyzer:
    def analyze(self, text: str) -> Analysis:
        if "معرض" in text:
            return self._exhibition(text)
        return self._film(text)

    @staticmethod
    def _mode_question(reqs, mode):
        if not reqs:
            return "ما نوع المشروع والخدمة المطلوبة؟"
        if mode is None:
            return "هل تريد جهة واحدة تتولى المشروع كاملاً أم متخصصين منفصلين لكل خدمة؟"
        return None

    def _exhibition(self, text: str) -> Analysis:
        design_done = "تصميم" in text and ("جاهز" in text or "مكتمل" in text)
        reqs = [Requirement("exhibition.design",
                            "explicit" if "تصميم" in text else "inferred",
                            "completed" if design_done else "proposed",
                            "التصميم جاهز" if design_done else "")]
        for code, kw in (("exhibition.production", "تنفيذ"), ("exhibition.lighting", "إضاءة"),
                         ("exhibition.installation", "تركيب")):
            reqs.append(Requirement(code, "explicit" if kw in text else "inferred", "proposed"))
        mode = "level_project" if ("شركة" in text or "جهة واحدة" in text) else None
        return Analysis(reqs, mode, self._mode_question(reqs, mode), "exhibition")

    def _film(self, text: str) -> Analysis:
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
        ptype = None
        if reqs:
            ptype = "documentary" if "وثائقي" in text else "film"
        return Analysis(reqs, mode, self._mode_question(reqs, mode), ptype)
