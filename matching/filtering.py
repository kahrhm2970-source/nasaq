"""constraint_checks: each of the 4 contract constraints is met | failed | unknown.
`unknown` is shown to the user and is NEVER treated as met or failed."""
from __future__ import annotations


def _c(status: str, note: str) -> dict:
    return {"status": status, "note": note}


def check_constraints(provider: dict, project: dict) -> dict:
    # budget
    if project.get("budget_sar") is None or provider.get("price_min_sar") is None:
        budget = _c("unknown", "السعر غير مثبت (قد يتطلب عرضاً مخصصاً)")
    elif provider["price_min_sar"] <= project["budget_sar"]:
        if project.get("minimum_price_is_estimate"):
            budget = _c("unknown", "الحد الأدنى المعلن لا يثبت تكلفة النطاق المطلوب")
        else:
            budget = _c("met", "الحد الأدنى المعلن ضمن الميزانية")
    else:
        budget = _c("failed", "الحد الأدنى المعلن أعلى من الميزانية")

    # availability
    if provider.get("available_from_days") is None or project.get("start_in_days") is None:
        availability = _c("unknown", "لا يوجد تاريخ توفر مؤكد")
    elif provider["available_from_days"] <= project["start_in_days"]:
        availability = _c("met", "التوفر المعلن يسبق موعد البدء")
    else:
        availability = _c("failed", "التوفر المعلن بعد موعد البدء")

    # city (declared coverage is a record point, not availability)
    pc = project.get("city")
    if not pc:
        city = _c("unknown", "مدينة المشروع غير محددة")
    elif not provider.get("city") and not provider.get("cities_served"):
        city = _c("unknown", "لا توجد بيانات مدينة للجهة")
    elif provider.get("city") == pc:
        city = _c("met", f"مقرها في {pc} حسب السجل")
    elif pc in provider.get("cities_served", []):
        city = _c("met", f"مقرها في {provider.get('city')} وتعلن تغطية {pc}؛ الترتيبات غير مؤكدة")
    else:
        city = _c("failed", f"لا تعلن تغطية {pc}")

    # deadline
    if provider.get("lead_time_days") is None or project.get("deadline_days") is None:
        deadline = _c("unknown", "مدة التنفيذ غير مثبتة")
    elif provider["lead_time_days"] <= project["deadline_days"]:
        deadline = _c("met", "مدة التنفيذ المعلنة ضمن الموعد")
    else:
        deadline = _c("failed", "مدة التنفيذ المعلنة تتجاوز الموعد")

    return {"budget": budget, "availability": availability, "city": city, "deadline": deadline}


def has_failed(checks: dict) -> bool:
    return any(v["status"] == "failed" for v in checks.values())
