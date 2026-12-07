"""Test helpers. Every service gets an EXPLICITLY injected fake model; nothing here depends
on OPENAI_API_KEY and nothing is selected automatically because a secret is missing."""
import os
import tempfile

from backend.tests.fake_model import DemoModel
from agent.service import AgentService
from backend.app.db.database import add_showcase_data, reset_demo_db, session
from backend.app.db.public_import import import_bundle, load_bundle
from backend.app.service import MatchingService


def new_db(public: bool = False, showcase: bool = False) -> str:
    path = os.path.join(tempfile.mkdtemp(), "demo_test.sqlite")
    reset_demo_db(path)
    with session(path) as conn:
        if showcase:
            add_showcase_data(conn)
        if public:
            import_bundle(conn, load_bundle())
    return path


def new_service(model=None, public: bool = False, showcase: bool = False, agent_service=None) -> MatchingService:
    return MatchingService(new_db(public=public, showcase=showcase),
                           agent_service=agent_service or AgentService(model or DemoModel()))


class ScriptedModel(DemoModel):
    """Fake model returning a fixed analysis; tool decisions follow DemoModel (first offered option,
    strategy by number of confirmed services)."""

    def __init__(self, analysis: dict):
        self.analysis = analysis

    def analyze(self, request, catalog):
        return dict(self.analysis, requirements=[dict(row) for row in self.analysis["requirements"]])


def explicit(*codes, state="proposed"):
    return [{"service_code": code, "source": "explicit", "state": state} for code in codes]


def analyze_confirm_match(svc, analysis_body=None, description="مشروع ثقافي للاختبار"):
    proposal = svc.analyze_project(dict(analysis_body or {}, description=description))
    requirements = [{"code": r["code"], "state": "confirmed" if r["state"] == "proposed" else r["state"]}
                    for r in proposal["requirements"]]
    svc.confirm_requirements(proposal["project_id"], {"requirements": requirements})
    return proposal, svc.run_match(proposal["project_id"])
