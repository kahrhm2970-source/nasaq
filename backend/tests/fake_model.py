"""Fake model for offline tests only. It is never imported by application code: the server and
the command-line demo always use the live model. Every result it produces is is_simulated=true."""
from __future__ import annotations

import json

EDIT_DESCRIPTION = "أحتاج متخصصاً مستقلاً للمونتاج فقط لفيلم وثائقي في الرياض."

_DOCUMENTARY = {
    "description_ar": "أريد فيلمًا وثائقيًا مدته 15 دقيقة عن التراث العمراني في الرياض. السيناريو جاهز، "
                      "وأحتاج التصوير وتسجيل الصوت والمونتاج. الميزانية 100 ألف ريال، والمدة ثلاثة أشهر، "
                      "وأريد جهة واحدة تتولى الإنتاج حتى النسخة النهائية.",
    "explicit_service_codes": ["film.cinematography", "film.location_sound", "film.editing"],
    "candidate_inferred_service_codes": ["film.production_management", "film.color_grading", "film.sound_post"],
    "completed_service_codes": ["film.scriptwriting"],
    "budget_sar": 100000,
    "deadline_days": 90,
}


def documentary() -> dict:
    """The reference documentary brief and its expected services (from the original synthetic spec)."""
    return json.loads(json.dumps(_DOCUMENTARY))


class DemoModel:
    """Deterministic fake: fixed analyses for the two reference briefs; tool decisions take the
    first offered option."""
    is_simulated = True

    def analyze(self, request: dict, catalog: dict) -> dict:
        reference = documentary()
        editing = request["description_ar"] == EDIT_DESCRIPTION
        explicit = ["film.editing"] if editing else reference["explicit_service_codes"]
        inferred = [] if editing else reference["candidate_inferred_service_codes"]
        completed = [] if editing else reference["completed_service_codes"]
        rows = [
            {"service_code": code, "source": source, "state": state}
            for codes, source, state in ((explicit, "explicit", "proposed"),
                                         (inferred, "inferred", "proposed"),
                                         (completed, "explicit", "completed"))
            for code in codes
        ]
        # Both reference briefs state a delivery preference explicitly.
        return {"requirements": rows, "project_type": "documentary", "city": "Riyadh",
                "budget_sar": None if editing else reference["budget_sar"],
                "deadline_days": None if editing else reference["deadline_days"],
                "duration_minutes": None if editing else 15,
                "delivery_preference": "specialists" if editing else "end_to_end"}

    def choose(self, history: list[dict], options: list[dict]) -> tuple:
        tool = options[0]["function"]
        # Enum fields take the first offered value; free-text fields stay empty (no simulated prose).
        args = {key: value["enum"][0] if "enum" in value else ""
                for key, value in tool["parameters"]["properties"].items()}
        if tool["name"] == "select_matching_strategy":
            services = json.loads(history[-1]["content"]).get("confirmed_services", [])
            single = len(services) == 1
            args = {"matching_mode": "service_level" if single else "project_level",
                    "rationale": "single_service" if single else "integrated_scope", "explanation_ar": ""}
        return f"stub-{len(history)}", tool["name"], args
