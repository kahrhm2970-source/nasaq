"""Iterative tool decision loop (single agent, fixed tool set)."""
from __future__ import annotations

import os
import uuid
from typing import Callable, Optional

from .analyzer import KeywordAnalyzer
from .event_logger import EventLogger
from .policy import RuleBasedPolicy
from .schemas import (Action, AgentState, MatchResult, Recommendation,
                      Requirement, RunLimits)
from .tool_registry import ToolRegistry


def confirm_all(requirements: list, mode: str) -> list:
    """Default confirmation: approves proposed items, keeps completed as is.
    In production the UI returns the user's approved list (or None = waiting)."""
    out = []
    for r in requirements:
        state = "completed" if r.state == "completed" else "confirmed"
        out.append(Requirement(r.code, r.origin, state, r.note))
    return out


def _summarize(tool: str, data: dict) -> str:
    if tool == "providers_search":
        return f"providers_search أعاد {len(data.get('candidates', []))} مرشحين"
    if tool == "provider_inspect":
        return f"تم فحص {data.get('provider_id')}"
    if tool == "candidates_rank":
        return f"تم ترتيب {len(data.get('ranked', []))} مرشحين"
    if tool == "alternatives_search":
        return f"تم العثور على {len(data.get('alternatives', []))} بدائل"
    if tool == "catalog_service_get":
        return f"قراءة {len(data.get('services', []))} خدمات من الكتالوج"
    return "قراءة سياق المشروع"


class AgentRuntime:
    def __init__(self, registry: ToolRegistry, analyzer=None, policy=None,
                 limits: Optional[RunLimits] = None, log_dir: Optional[str] = None):
        self.registry = registry
        self.analyzer = analyzer or KeywordAnalyzer()
        self.policy = policy or RuleBasedPolicy()
        self.limits = limits or RunLimits()
        self.registry.timeout_s = self.limits.tool_timeout_s
        self.log_dir = log_dir

    # ------------------------------------------------------------------
    def run(self, project_text: str,
            confirm: Optional[Callable[[list, str], Optional[list]]] = confirm_all,
            project_id: str = "P-001") -> MatchResult:
        run_id = uuid.uuid4().hex[:8]
        path = os.path.join(self.log_dir, f"{run_id}.jsonl") if self.log_dir else None
        log = EventLogger(run_id, is_simulated=True, path=path)
        s = AgentState(project_text=project_text, project_id=project_id)

        # 1) Analysis
        analysis = self.analyzer.analyze(project_text)
        s.mode_matching = analysis.mode_matching
        log.log("analyze", f"تحليل المشروع: {len(analysis.requirements)} متطلبات، النمط {analysis.mode_matching}",
                "استخراج نوع المشروع والمتطلبات من وصف المستخدم.")
        if analysis.clarifying_question:
            log.log("finish", analysis.clarifying_question, "غموض مؤثر يستدعي سؤال المستخدم.", status="waiting")
            return self._result(run_id, "needs_input", s, log, [], analysis.clarifying_question)

        # 2) Human confirmation
        confirmed = confirm(analysis.requirements, analysis.mode_matching) if confirm else None
        if confirmed is None:
            log.log("await_confirmation", "بانتظار اعتماد المستخدم للمتطلبات المقترحة",
                    "لا مطابقة قبل اعتماد المستخدم.", status="waiting")
            return self._result(run_id, "needs_input", s, log, [], "بانتظار اعتماد المستخدم.")
        s.requirements = confirmed
        if not s.active_codes():
            log.log("finish", "لا توجد خدمات مطلوبة بعد الاعتماد", "كل المتطلبات مكتملة أو غير معتمدة.",
                    status="waiting")
            return self._result(run_id, "needs_input", s, log, [], "لا توجد خدمات مطلوبة للمطابقة.")

        # 3) Planning
        log.log("plan", f"نمط المطابقة: {s.mode_matching}؛ الخدمات: {', '.join(s.active_codes())}",
                "اختيار النمط بحسب طلب المستخدم وتحديد الخدمات المعتمدة فقط.")

        # 4) Tool cycle
        while True:
            if s.calls >= self.limits.max_tool_calls:
                log.log("finish", "تم بلوغ الحد الأقصى لاستدعاء الأدوات", "حد أمان تشغيلي.", status="success")
                status = "partial_results" if self._primary(s) else "no_suitable_match"
                return self._result(run_id, status, s, log, self._recs(s), "بلوغ حد استدعاء الأدوات.")

            action: Action = self.policy.choose_next(s, self.limits)
            if action.tool is None:
                log.log("finish", f"انتهاء التشغيل: {action.finish_status}", action.reason_ar,
                        status="failed" if action.finish_status == "failed" else "success")
                return self._result(run_id, action.finish_status, s, log, self._recs(s), action.reason_ar)

            self._execute(action, s, log)

    # ------------------------------------------------------------------
    def _execute(self, a: Action, s: AgentState, log: EventLogger) -> None:
        s.calls += 1
        if a.tool == "providers_search":
            s.search_attempts.append(a.meta["attempt_key"])
        res = self.registry.call(a.tool, a.args)
        s.last_result = res

        if not res.ok:
            s.failures[a.tool] = s.failures.get(a.tool, 0) + 1
            if a.tool == "provider_inspect":
                s.inspect_failed.add(a.args["provider_id"])
            if a.tool == "alternatives_search":
                s.alternatives_searched = True
            log.log("failed_tool", f"فشلت الأداة {a.tool}: {res.error}", a.reason_ar,
                    tool_name=a.tool, status="failed")
            return

        d = res.data
        if a.tool == "context_project_get":
            s.context = d
        elif a.tool == "catalog_service_get":
            s.catalog = d
        elif a.tool == "providers_search":
            for c in d["candidates"]:
                s.candidates.setdefault(c["provider_id"], c)
        elif a.tool == "provider_inspect":
            s.inspected[d["provider_id"]] = d
        elif a.tool == "candidates_rank":
            s.ranked, s.ranked_done = d["ranked"], True
        elif a.tool == "alternatives_search":
            s.alternatives, s.alternatives_searched = d["alternatives"], True

        log.log("tool_call", _summarize(a.tool, d), a.reason_ar, tool_name=a.tool)
        if a.tool == "providers_search":
            enough = len(s.candidates) >= self.limits.min_candidates
            log.log("evaluate", f"عدد المرشحين {len(s.candidates)}: " + ("كافٍ" if enough else "غير كافٍ"),
                    "تقييم كفاية نتيجة البحث قبل اختيار الخطوة التالية.", tool_name=a.tool)

    def _primary(self, s: AgentState) -> bool:
        return (bool(s.ranked) and s.ranked[0].get("eligible_primary", True)
                and s.ranked[0]["score"] >= self.limits.weak_score)

    def _recs(self, s: AgentState) -> list:
        recs, seen = [], set()
        for i, r in enumerate(s.ranked):
            strong = r["score"] >= self.limits.weak_score and r.get("eligible_primary", True)
            if i == 0 and strong:
                role, note = "primary", r.get("difference_note", "")
            else:
                role = "alternative"
                note = r.get("difference_note") or (
                    "بديل أقل ترتيباً" if strong else "تطابق ضعيف؛ ليس تطابقاً كاملاً")
            recs.append(Recommendation(role, r["provider_id"], r["name"], r["score"], r["evidence"],
                                       r.get("availability", "unknown"), r.get("price", "unknown"), note,
                                       r.get("details", {})))
            seen.add(r["provider_id"])
        for alt in s.alternatives:
            if alt["provider_id"] not in seen:
                recs.append(Recommendation("alternative", alt["provider_id"], alt["name"], None, [],
                                           difference_note=alt.get("difference_note", ""),
                                           details=alt.get("details", {})))
        return recs

    def _result(self, run_id, status, s, log, recs, stop_reason) -> MatchResult:
        notes = []
        if recs:
            notes.append("السعر والتوفر unknown ما لم تثبته الأدوات؛ لم يتم أي تواصل خارجي.")
        if any(r.role == "alternative" for r in recs):
            notes.append("البدائل ليست تطابقاً كاملاً وتحمل ملاحظة الاختلاف.")
        if log.is_simulated:
            notes.append("قرارات الوكيل مبنية على قواعد ثابتة (is_simulated=true).")
        return MatchResult(run_id, status, s.mode_matching, s.requirements, recs, notes,
                           stop_reason, log.events)
