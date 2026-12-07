"""Evaluate the four contract constraints against the directory records."""
from __future__ import annotations

from nasaq_contract.cities import city_label_ar, normalize_city


_DIGITS = str.maketrans("0123456789,.", "٠١٢٣٤٥٦٧٨٩٬٫")


def number_ar(value) -> str:
    return f"{value:,.2f}".rstrip("0").rstrip(".").translate(_DIGITS)


def _c(status: str, note: str) -> dict:
    return {"status": status, "note": note}


def _budget(provider: dict, project: dict) -> dict:
    minimum = provider.get("price_min_sar")
    cap = project.get("budget_sar") if project.get("mode_matching") != "level_service" else None
    budget = f"ميزانية المشروع {number_ar(cap)} ريال. " if cap is not None else ""
    if minimum is None:
        return _c("unknown", budget + "لا يوجد سعر مسجّل للمزوّد. يلزم عرض سعر للنطاق المطلوب.")
    prices = budget + f"الحد الأدنى المسجّل {number_ar(minimum)} ريال. "
    if cap is not None and minimum > cap:
        return _c("failed", prices + f"الحد الأدنى يتجاوز الميزانية بـ{number_ar(minimum - cap)} ريال.")
    if cap is not None and minimum < cap:
        prices += f"الفارق بين الميزانية والحد الأدنى {number_ar(cap - minimum)} ريال. "
    status = "unknown" if cap is None or project.get("minimum_price_is_estimate") else "met"
    return _c(status, prices + "التكلفة النهائية تحتاج عرض سعر للنطاق المطلوب.")


def _availability(provider: dict, project: dict) -> dict:
    available = provider.get("available_from_days")
    start = project.get("start_in_days")
    if available is None:
        return _c("unknown", "لا توجد بيانات توفّر مسجّلة لهذا المزوّد.")
    recorded = f"التوفّر المسجّل بعد {number_ar(available)} يومًا. " if available else "التوفّر المسجّل يبدأ اليوم. "
    if start is None:
        missing = "حددت شهر البدء. يلزم تحديد اليوم لمقارنة التوفّر." if project.get("start_month") else "يلزم موعد بدء لمقارنة التوفّر."
        return _c("unknown", recorded + missing)
    target = f"موعد بدء المشروع بعد {number_ar(start)} يومًا." if start else "موعد بدء المشروع اليوم."
    return _c("met" if available <= start else "failed", recorded + target)


def _city(provider: dict, project: dict) -> dict:
    # Both sides are normalised, so legacy rows and spelling variants compare equal.
    project_city = normalize_city(project.get("city"))
    provider_city = normalize_city(provider.get("city"))
    areas = {normalize_city(area) for area in provider.get("cities_served", [])} - {None}
    if not project_city:
        return _c("unknown", "مدينة المشروع غير محددة.")
    if not provider_city and not areas:
        return _c("unknown", "لا توجد بيانات مدينة لهذا المزوّد.")
    city = city_label_ar(project_city)
    if provider_city == project_city:
        return _c("met", f"مقر المزوّد في {city} حسب الدليل.")
    if project_city in areas:
        return _c("met", f"المزوّد يعلن تغطية {city} حسب الدليل.")
    return _c("failed", f"تغطية {city} غير مسجّلة لهذا المزوّد.")


def _deadline(provider: dict, project: dict) -> dict:
    lead = provider.get("lead_time_days")
    deadline = project.get("deadline_days")
    if lead is None:
        return _c("unknown", "مدة تنفيذ المزوّد غير مسجّلة.")
    recorded = f"مدة التنفيذ المسجّلة {number_ar(lead)} يومًا. "
    if deadline is None:
        return _c("unknown", recorded + "مهلة المشروع غير محددة.")
    return _c("met" if lead <= deadline else "failed", recorded + f"المهلة المطلوبة {number_ar(deadline)} يومًا.")


def check_constraints(provider: dict, project: dict) -> dict:
    return {
        "budget": _budget(provider, project),
        "availability": _availability(provider, project),
        "city": _city(provider, project),
        "deadline": _deadline(provider, project),
    }


def has_failed(checks: dict) -> bool:
    return any(value["status"] == "failed" for value in checks.values())
