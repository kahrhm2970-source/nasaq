"""Confirm an Arabic project proposal and run matching on SQLite (CLI).

Without --offline this uses the live model (OPENAI_API_KEY required). --offline injects
DemoModel, an explicit fake used for tests and local demonstrations: every event it
produces is marked is_simulated=true.
"""
from __future__ import annotations

import argparse
import json
import sys
from uuid import uuid4

from matching.demo import demo_database
from matching.sqlite_tools import MatchingTools

from .model import ModelError
from .service import AgentService

EDIT_DESCRIPTION = "أحتاج متخصصاً مستقلاً للمونتاج فقط لفيلم وثائقي في الرياض."


class DemoModel:
    """Offline fake model with fixed decisions for the bundled demo descriptions only."""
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
        # Both bundled descriptions state a delivery preference explicitly.
        return {"requirements": rows, "project_type": "documentary", "city": "Riyadh",
                "budget_sar": None if editing else reference["budget_sar"],
                "deadline_days": None if editing else reference["deadline_days"],
                "duration_minutes": None if editing else 15,
                "delivery_preference": "specialists" if editing else "end_to_end"}

    def choose(self, history: list[dict], options: list[dict]) -> tuple:
        tool = options[0]["function"]
        # Enum fields take the first offered value; free-text fields stay empty (nothing is simulated as model prose).
        args = {key: value["enum"][0] if "enum" in value else ""
                for key, value in tool["parameters"]["properties"].items()}
        if tool["name"] == "select_matching_strategy":
            services = json.loads(history[-1]["content"]).get("confirmed_services", [])
            single = len(services) == 1
            args = {"matching_mode": "service_level" if single else "project_level",
                    "rationale": "single_service" if single else "integrated_scope", "explanation_ar": ""}
        return f"stub-{len(history)}", tool["name"], args


def documentary() -> dict:
    from pathlib import Path
    reference = Path(__file__).resolve().parents[1] / "02_Synthetic_Data/derived/pdf_reference_data.json"
    data = json.loads(reference.read_text(encoding="utf-8"))
    return next(row for row in data["projects"] if row["project_type"] == "documentary")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Inject the fake DemoModel; real SQLite tools.")
    parser.add_argument("--scope", choices=("documentary", "editing"), default="documentary")
    parser.add_argument("--db")
    args = parser.parse_args()
    if args.offline:
        print("Offline demo: model decisions are SIMULATED by DemoModel. SQLite tools execute locally.",
              file=sys.stderr)
    request = {"id": f"demo-{args.scope}", "description_ar":
               EDIT_DESCRIPTION if args.scope == "editing" else documentary()["description_ar"]}
    try:
        service = AgentService(DemoModel() if args.offline else None)
        proposal = service.analyze_project(request)
        print(json.dumps(proposal, ensure_ascii=True, indent=2))
        if proposal.get("clarifying_question"):
            print("Project needs clarification before matching.", file=sys.stderr)
            return 0
        if not proposal.get("project_type"):
            print("Project type is unknown; clarify the description first.", file=sys.stderr)
            return 0
        try:
            approval = input("Approve the explicit proposed requirements? [y/N] ")
        except EOFError:
            approval = ""
        if approval.strip().lower() not in {"y", "yes", "نعم"}:
            print("Awaiting confirmation.")
            return 0
        proposal["confirmation_status"] = "confirmed"
        for row in proposal["requirements"]:
            if row["state"] == "proposed" and row["source"] == "explicit":
                row["state"] = "confirmed"
        with demo_database(args.db) as path:
            result = service.run_matching(proposal, MatchingTools(path), uuid4().hex)
        print(json.dumps(result, ensure_ascii=True, indent=2))
        return 1 if result["run_status"] == "failed" else 0
    except (ModelError, ValueError) as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
