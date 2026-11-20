import os
import tempfile

from backend.app.db.database import reset_demo_db
from backend.app.service import MatchingService

FILM = "أريد فيلماً وثائقياً عن التراث العمراني في الرياض، السيناريو جاهز، وأريد شركة تتولى العمل"
EXH = "أريد تجهيز معرض في الرياض، التصميم جاهز، وأريد شركة تتولى التنفيذ والإضاءة والتركيب"
EDIT = "أحتاج مونتيراً لفيلمي الوثائقي في الرياض"


def new_service(**kw):
    path = os.path.join(tempfile.mkdtemp(), "demo_test.sqlite")
    reset_demo_db(path)
    return MatchingService(path, **kw)


def confirm_all(svc, project_id, analysis):
    reqs = [{"code": r["code"], "state": "completed" if r["state"] == "completed" else "confirmed"}
            for r in analysis["requirements"]]
    return svc.confirm_requirements(project_id, {"requirements": reqs, "mode_matching": analysis["mode_matching"]})


def full_flow(svc, text):
    a = svc.analyze_project({"description": text})
    confirm_all(svc, a["project_id"], a)
    return a, svc.run_match(a["project_id"])
