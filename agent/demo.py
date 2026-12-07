"""Analyse an Arabic brief with the live model, ask for approval, then run matching on SQLite (CLI).

Requires OPENAI_API_KEY. There is no offline or rule-based mode; offline fakes live in the tests.

    python -m agent.demo --scope editing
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
DOCUMENTARY_DESCRIPTION = ("أريد فيلمًا وثائقيًا مدته 15 دقيقة عن التراث العمراني في الرياض. السيناريو جاهز، "
                           "وأحتاج التصوير وتسجيل الصوت والمونتاج. الميزانية 100 ألف ريال، والمدة ثلاثة أشهر، "
                           "وأريد جهة واحدة تتولى الإنتاج حتى النسخة النهائية.")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scope", choices=("documentary", "editing"), default="documentary")
    parser.add_argument("--db")
    args = parser.parse_args()
    request = {"id": f"demo-{args.scope}", "description_ar":
               EDIT_DESCRIPTION if args.scope == "editing" else DOCUMENTARY_DESCRIPTION}
    try:
        service = AgentService()  # live model only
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
