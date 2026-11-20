"""Decision policy: picks the next tool from the latest observation.
Rule-based so it is deterministic/testable; an LLM policy must return the
same `Action` objects and is validated against ALLOWED_TOOLS by the registry."""
from __future__ import annotations

from .schemas import Action, AgentState, RunLimits


class RuleBasedPolicy:
    def _plans(self, s: AgentState) -> list:
        ctx = s.context or {}
        tags = list(ctx.get("tags", []))
        terms = list(ctx.get("portfolio_terms", []))
        related = [t for t in ctx.get("related_terms", []) if t not in terms]
        plans = []
        if tags:
            plans.append(("only_tag", tags, []))
        if terms:
            plans.append(("capabilities_and_portfolio", tags, terms))
        if terms and related:
            plans.append(("capabilities_and_portfolio", tags, terms + related))
        return plans

    @staticmethod
    def _key(mode, tags, terms):
        return (mode, tuple(sorted(tags)), tuple(sorted(terms)))

    def _next_plan(self, s: AgentState, limits: RunLimits):
        if len(s.search_attempts) >= 1 + limits.max_search_revisions:
            return None
        for mode, tags, terms in self._plans(s):
            if self._key(mode, tags, terms) not in s.search_attempts:
                return mode, tags, terms
        return None

    def _alt_action(self, s: AgentState, why: str) -> Action:
        ctx = s.context or {}
        return Action("alternatives_search",
                      {"service_codes": s.active_codes(),
                       "portfolio_terms": ctx.get("portfolio_terms", []),
                       "exclude_ids": list(s.inspected.keys()),
                       "project_id": s.project_id, "level": s.mode_matching,
                       "reason": why},
                      why)

    def choose_next(self, s: AgentState, limits: RunLimits) -> Action:
        if s.context is None:
            if s.failures.get("context_project_get"):
                return Action.finish("failed", "فشلت قراءة سياق المشروع ولا يمكن المتابعة دون بياناته.")
            return Action("context_project_get", {"project_id": s.project_id},
                          "قراءة وصف المشروع والمتطلبات المؤكدة قبل أي بحث.")

        if s.catalog is None and not s.failures.get("catalog_service_get"):
            return Action("catalog_service_get", {},
                          "التحقق من أكواد الخدمات المعتمدة دون اختراع أكواد جديدة.")

        # ---- search phase ----
        if len(s.candidates) < limits.min_candidates:
            plan = self._next_plan(s, limits)
            if plan:
                mode, tags, terms = plan
                last = s.last_result
                if not s.search_attempts:
                    reason = "البدء بالبحث بالوسوم لأنه الأضيق والأدق."
                elif last and not last.ok and last.tool == "providers_search":
                    reason = "فشلت أداة البحث السابقة؛ التعافي بوضع بحث بديل."
                else:
                    reason = (f"المرشحون غير كافين ({len(s.candidates)} من {limits.min_candidates}) "
                              "فتوسيع البحث إلى الأعمال السابقة ضمن الشروط المسموحة.")
                return Action("providers_search",
                              {"mode_search": mode, "tags": tags, "portfolio_terms": terms,
                               "service_codes": s.active_codes(), "level": s.mode_matching,
                               "project_id": s.project_id},
                              reason, meta={"attempt_key": self._key(mode, tags, terms)})
            # search options exhausted
            if s.search_attempts and s.failures.get("providers_search", 0) >= len(s.search_attempts):
                return Action.finish("failed", "فشلت كل محاولات البحث ولا توجد بيانات مرشحين.")
            if not s.alternatives_searched and not s.failures.get("alternatives_search"):
                return self._alt_action(s, "لا مرشحين مناسبين بعد استنفاد البحث؛ البحث عن بدائل موسومة بالاختلاف.")
            return Action.finish("no_suitable_match",
                                 "لا توجد جهات مناسبة بعد استنفاد حدود البحث؛ لا تُملأ البطاقات.")

        # ---- inspect phase ----
        pending = [p for p in s.candidates if p not in s.inspected and p not in s.inspect_failed]
        if pending and len(s.inspected) + len(s.inspect_failed) < limits.max_inspect:
            pid = pending[0]
            return Action("provider_inspect", {"provider_id": pid},
                          f"فحص دليل الخدمات والأعمال السابقة للمرشح {pid} قبل الترتيب.")

        # ---- rank phase ----
        if not s.ranked_done:
            if not s.inspected or s.failures.get("candidates_rank"):
                return Action.finish("failed", "تعذّر فحص المرشحين أو ترتيبهم؛ إيقاف آمن دون توصيات.")
            ctx = s.context or {}
            return Action("candidates_rank",
                          {"profiles": list(s.inspected.values()),
                           "tags": ctx.get("tags", []),
                           "portfolio_terms": ctx.get("portfolio_terms", []),
                           "service_codes": s.active_codes(), "level": s.mode_matching,
                           "project_id": s.project_id,
                           "candidate_ids": list(s.inspected.keys())},
                          "ترتيب المرشحين الذين تم فحصهم وفق السياسة الثابتة.")

        top = s.ranked[0]["score"] if s.ranked else 0.0
        has_primary = bool(s.ranked) and s.ranked[0].get("eligible_primary", True) and top >= limits.weak_score
        if has_primary:
            return Action.finish("completed", "نتائج كافية: يوجد مرشح أساسي مدعوم بأدلة.")
        if not s.alternatives_searched and not s.failures.get("alternatives_search"):
            return self._alt_action(s, f"أعلى درجة ({top}) أقل من الحد؛ البحث عن بدائل مفسرة.")
        return Action.finish("no_suitable_match", "التطابق ضعيف؛ لا يوجد مرشح أساسي مناسب.")
