from fastapi.testclient import TestClient

from backend.app.main import create_app
from ._helpers import FILM, new_service


def test_http_requires_confirmation_and_returns_persisted_result():
    with TestClient(create_app(service=new_service())) as client:
        assert client.get("/api/health").json() == {"status": "ok"}
        assert client.get("/docs").status_code == 200
        bad = client.post("/api/projects/analyze", content=b'{"description": 1}')
        assert bad.status_code == 422
        created = client.post("/api/projects/analyze", json={"description": FILM})
        assert created.status_code == 201
        analysis = created.json()
        url = f"/api/projects/{analysis['project_id']}"
        assert client.post(f"{url}/match").status_code == 409
        malformed = client.put(f"{url}/requirements", json={
            "requirements": [{"code": [], "state": "confirmed"}],
        })
        assert malformed.status_code == 422
        requirements = [
            {"code": row["code"], "state": "completed" if row["state"] == "completed" else "confirmed"}
            for row in analysis["requirements"]
        ]
        confirmed = client.put(f"{url}/requirements", json={"requirements": requirements})
        assert confirmed.status_code == 200
        matched = client.post(f"{url}/match")
        assert matched.status_code == 200
        result = matched.json()
        assert result["status_run"] == "completed"
        got = client.get(f"/api/matching-runs/{result['run_id']}")
        assert got.status_code == 200
        assert got.json()["result"]["recommendations"] == result["recommendations"]


def test_http_new_agent_analyzes_matches_and_persists():
    from agent.demo import DemoModel, EDIT_DESCRIPTION, documentary
    from agent.service import AgentService

    service = new_service(agent_service=AgentService(DemoModel()))
    with TestClient(create_app(service=service)) as client:
        for description, expected in [
            (EDIT_DESCRIPTION, "completed"),
            (documentary()["description_ar"], "no_suitable_match"),
        ]:
            response = client.post("/api/projects/analyze", json={"description": description})
            assert response.status_code == 201
            proposal = response.json()
            endpoint = f"/api/projects/{proposal['project_id']}"
            assert client.post(f"{endpoint}/match").status_code == 409
            requirements = [
                {"code": row["code"], "state": "confirmed"
                 if row["state"] == "proposed" and row["origin"] == "explicit" else row["state"]}
                for row in proposal["requirements"]
            ]
            assert client.put(f"{endpoint}/requirements", json={"requirements": requirements}).status_code == 200
            matched = client.post(f"{endpoint}/match")
            assert matched.status_code == 200, matched.text
            result = matched.json()
            assert result["status_run"] == expected
            assert result["is_simulated"]
            assert all(event["timestamp"] is None for event in result["events"])
            if expected == "completed":
                assert result["recommendations"][0]["provider_id"] == "PROV-011C"
                assert result["recommendations"][0]["refs_evidence"] == ["PF-011C-01"]
                evidence, = result["recommendations"][0]["portfolio_evidence"]
                assert evidence == {"id": "PF-011C-01", "title": "مونتاج وثائقي (تجريبي)", "year": 2024}
                assert result["is_synthetic_demo"]
            else:
                assert result["recommendations"] == []
                assert any(event["event_type"] == "search_revised" for event in result["events"])
            assert client.get(f"/api/matching-runs/{result['run_id']}").json()["result"] == result


def test_http_weak_search_expands_and_persists_evidence():
    from agent.demo import DemoModel, EDIT_DESCRIPTION
    from agent.service import AgentService
    from backend.app.db.database import session

    class IntegratedEditingModel(DemoModel):
        def analyze(self, request, catalog):
            return dict(super().analyze(request, catalog), delivery_preference="end_to_end")

    service = new_service(agent_service=AgentService(IntegratedEditingModel()))
    with session(service.db_path) as conn:
        conn.execute("UPDATE providers SET tags_json = ? WHERE id = ?",
                     ('["documentary"]', "PROV-001A"))
        conn.execute("INSERT INTO services_provider VALUES (?, ?)", ("PROV-001A", "editing.film"))

    with TestClient(create_app(service=service)) as client:
        response = client.post("/api/projects/analyze", json={"description": EDIT_DESCRIPTION})
        assert response.status_code == 201
        proposal = response.json()
        endpoint = f"/api/projects/{proposal['project_id']}"
        approval = {"requirements": [{"code": proposal["requirements"][0]["code"],
                                       "state": "confirmed"}]}
        assert client.put(f"{endpoint}/requirements", json=approval).status_code == 200
        matched = client.post(f"{endpoint}/match")
        assert matched.status_code == 200, matched.text
        result = matched.json()
        assert result["status_run"] == "completed"
        assert result["is_simulated"]
        assert [event["tool_name"] for event in result["events"] if event["tool_name"]] == [
            "search_providers", "rank_candidates", "search_providers", "rank_candidates",
            "inspect_provider",
        ]
        recommendation, = result["recommendations"]
        assert recommendation["provider_id"] == "PROV-003F"
        assert recommendation["refs_evidence"]
        assert client.get(f"/api/matching-runs/{result['run_id']}").json()["result"] == result


def test_analysis_keeps_specialist_mode_and_role_note_with_clarification():
    from agent.demo import DemoModel, EDIT_DESCRIPTION
    from agent.service import AgentService

    class EditingWithQuestion(DemoModel):
        def analyze(self, request, catalog):
            proposal = super().analyze(request, catalog)
            proposal["requirements"][0]["note"] = "المطلوب مونتير مستقل."
            proposal["clarifying_question"] = "هل لديك موعد تسليم محدد؟"
            return proposal

    service = new_service(agent_service=AgentService(EditingWithQuestion()))
    with TestClient(create_app(service=service)) as client:
        response = client.post("/api/projects/analyze", json={"description": EDIT_DESCRIPTION})
        assert response.status_code == 201
        proposal = response.json()
        assert proposal["mode_matching"] == "level_service"
        assert proposal["requirements"][0]["note"] == "المطلوب مونتير مستقل."
        assert proposal["clarifying_question"]
        assert client.post(f"/api/projects/{proposal['project_id']}/match").status_code == 409


def test_analysis_exposes_and_stores_action_film_constraints(tmp_path):
    from agent.service import AgentService
    from backend.app.db.database import reset_demo_db, session

    class ActionFilmModel:
        is_simulated = True

        def analyze(self, request, catalog):
            return {
                "project_type": "action_film",
                "project_type_label_ar": "فيلم أكشن",
                "city": "Jeddah",
                "budget_sar": 100_000,
                "deadline_days": 60,
                "start_month": "2026-12",
                "delivery_preference": "unsure",
                "requirements": [{"service_code": "film.directing", "source": "inferred",
                                  "state": "proposed"}],
            }

    path = str(tmp_path / "demo-legacy.sqlite")
    reset_demo_db(path)
    with session(path) as conn:
        conn.execute("ALTER TABLE projects DROP COLUMN start_month")
        original_projects = conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0]

    app = create_app(db_path=path)
    service = app.state.service
    service.agent_service = AgentService(ActionFilmModel())
    with TestClient(app) as client:
        body = {"description": "احتاج الى بناء فلم اكشن في جدة لدي ميزانية 100 الف "
                               "وسوف ابدا الشهر القادم ولدي شهران لانجز الفلم"}
        response = client.post("/api/projects/analyze", json=body)
        assert response.status_code == 201, response.text
        proposal = response.json()
        expected = {"project_type": "action_film", "city": "Jeddah", "budget_sar": 100_000,
                    "deadline_days": 60, "start_in_days": None, "start_month": "2026-12"}
        stored = service.repo.get_project(proposal["project_id"])
        assert {k: proposal[k] for k in expected} == expected
        assert {k: stored[k] for k in expected} == expected
        assert proposal["mode_matching"] is None
        assert proposal["project_type_label_ar"] == "فيلم أكشن"
        suggestion, = proposal["requirements"]
        assert (suggestion["origin"], suggestion["state"]) == ("inferred", "proposed")
        assert client.post(f"/api/projects/{proposal['project_id']}/match").status_code == 409

        exact = client.post("/api/projects/analyze", json=dict(body, start_in_days=0)).json()
        assert exact["start_in_days"] == 0 and exact["start_month"] is None
    with session(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == original_projects + 2
