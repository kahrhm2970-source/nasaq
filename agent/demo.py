"""Confirm an Arabic project proposal and run matching on SQLite."""
from __future__ import annotations

import argparse
import json
import sys
from uuid import uuid4

from matching.demo import demo_database
from matching.sqlite_tools import MatchingTools

from .model import ModelError
from .service import AgentService, REFERENCE

EDIT_DESCRIPTION = "أحتاج متخصصاً مستقلاً للمونتاج فقط لفيلم وثائقي في الرياض."


class DemoModel:
    """Offline stub decisions for just the bundled demo descriptions."""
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
        return {"requirements": rows, "project_type": "documentary", "city": "Riyadh",
                "budget_sar": None if editing else reference["budget_sar"],
                "deadline_days": None if editing else reference["deadline_days"],
                "duration_minutes": None if editing else 15,
                "delivery_preference": "specialists" if editing else "end_to_end"}

    def choose(self, history: list[dict], options: list[dict]) -> tuple:
        tool = options[0]["function"]
        args = {key: value["enum"][0] for key, value in tool["parameters"]["properties"].items()}
        return f"stub-{len(history)}", tool["name"], args


def documentary() -> dict:
    data = json.loads(REFERENCE.read_text(encoding="utf-8"))
    return next(row for row in data["projects"] if row["project_type"] == "documentary")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Stub model; real SQLite tools.")
    parser.add_argument("--scope", choices=("documentary", "editing"), default="documentary")
    parser.add_argument("--db")
    args = parser.parse_args()
    if args.offline:
        print("Offline demo. Model decisions are simulated. SQLite tools execute locally.", file=sys.stderr)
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
            project_type = input("Project type (e.g. documentary): ").strip()
            if not project_type:
                return 0
            proposal["project_type"] = project_type
        if proposal["delivery_preference"] == "unsure":
            preference = input("Delivery preference [specialists/end_to_end]: ").strip()
            if preference not in {"specialists", "end_to_end"}:
                return 0
            proposal["delivery_preference"] = preference
        try:
            if not proposal["project_type"]:
                project_type = input("Project type [documentary/exhibition]: ").strip()
                if project_type not in {"documentary", "exhibition"}:
                    return 0
                proposal["project_type"] = project_type
            if proposal["delivery_preference"] == "unsure":
                preference = input("Delivery preference [specialists/end_to_end]: ").strip()
                if preference not in {"specialists", "end_to_end"}:
                    return 0
                proposal["delivery_preference"] = preference
            approval = input("Approve the explicit proposed requirements and delivery preference? [y/N] ")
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
