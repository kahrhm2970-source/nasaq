from fastapi.testclient import TestClient

from backend.app.main import create_app
from backend.tests.fake_model import EDIT_DESCRIPTION
from ._helpers import new_service


def test_http_requires_confirmation_and_returns_persisted_result():
    with TestClient(create_app(service=new_service())) as client:
        assert client.get("/api/health").json() == {"status": "ok", "agent": {"ready": True, "simulated": True}}
        catalog = client.get("/api/catalog").json()
        assert len(catalog["services"]) == 31 and "editing.film" not in {s["code"] for s in catalog["services"]}
        assert client.get("/docs").status_code == 200
        bad = client.post("/api/projects/analyze", content=b'{"description": 1}')
        assert bad.status_code == 422
        created = client.post("/api/projects/analyze", json={"description": EDIT_DESCRIPTION})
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
    from backend.tests.fake_model import DemoModel, EDIT_DESCRIPTION, documentary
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
                assert evidence == {"id": "PF-011C-01", "title": "مونتاج وثائقي (تجريبي)", "year": 2024,
                                    "delivery": "specialist", "service_codes": ["film.editing"],
                                    "scope_ar": None, "is_synthetic_demo": True, "source_url": None,
                                    "verification": None}
                values = result["recommendations"][0]["constraint_values"]
                assert values["budget_sar"] is None and values["minimum_price_sar"] is None
                assert values["available_from_days"] is None and values["provider_city"] == "Riyadh"
                assert result["is_synthetic_demo"]
            else:
                assert result["recommendations"] == []
                assert any(event["event_type"] == "search_revised" for event in result["events"])
            assert client.get(f"/api/matching-runs/{result['run_id']}").json()["result"] == result


def test_http_weak_search_expands_and_persists_evidence():
    from backend.tests.fake_model import DemoModel, EDIT_DESCRIPTION
    from agent.service import AgentService
    from backend.app.db.database import session

    class IntegratedEditingModel(DemoModel):
        def analyze(self, request, catalog):
            return dict(super().analyze(request, catalog), delivery_preference="end_to_end")

    service = new_service(agent_service=AgentService(IntegratedEditingModel()))
    with session(service.db_path) as conn:
        conn.execute("UPDATE providers SET tags_json = ? WHERE id = ?",
                     ('["documentary"]', "PROV-001A"))
        conn.execute("INSERT INTO services_provider VALUES (?, ?)", ("PROV-001A", "film.editing"))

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
    from backend.tests.fake_model import DemoModel, EDIT_DESCRIPTION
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
        assert proposal["user_delivery_preference"] == "specialists"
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
        assert proposal["user_delivery_preference"] is None
        assert proposal["project_type_label_ar"] == "فيلم أكشن"
        suggestion, = proposal["requirements"]
        assert (suggestion["origin"], suggestion["state"]) == ("inferred", "proposed")
        assert client.post(f"/api/projects/{proposal['project_id']}/match").status_code == 409

        exact = client.post("/api/projects/analyze", json=dict(body, start_in_days=0)).json()
        assert exact["start_in_days"] == 0 and exact["start_month"] is None
    with session(path) as conn:
        assert conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == original_projects + 2


def test_action_match_compares_verified_options_and_budget(tmp_path):
    from backend.tests.fake_model import DemoModel
    from agent.service import AgentService

    class ActionFilmModel(DemoModel):
        def analyze(self, request, catalog):
            return {
                "project_type": "action_film", "city": "Jeddah", "delivery_preference": "end_to_end",
                "budget_sar": 100_000, "deadline_days": 60, "start_in_days": 21,
                "requirements": [{"service_code": code, "source": "explicit", "state": "proposed"}
                                 for code in ("film.directing", "film.cinematography", "film.editing")],
            }

    app = create_app(db_path=str(tmp_path / "demo-showcase.sqlite"))
    app.state.service.agent_service = AgentService(ActionFilmModel())
    with TestClient(app) as client:
        def match(**constraints):
            response = client.post("/api/projects/analyze", json={"description": "فيلم أكشن في جدة", **constraints})
            assert response.status_code == 201
            project = response.json()
            path = f"/api/projects/{project['project_id']}"
            status = client.put(path + "/requirements", json={"requirements": [
                {"code": requirement["code"], "state": "confirmed"} for requirement in project["requirements"]
            ]})
            assert status.status_code == 200
            response = client.post(path + "/match")
            assert response.status_code == 200, response.text
            result = response.json()
            assert client.get(f"/api/matching-runs/{result['run_id']}").json()["result"] == result
            return result

        result = match()
        best, other = result["recommendations"]
        assert (best["provider_id"], best["recommendation_type"]) == ("DEMO-ACT-01", "primary")
        assert (other["provider_id"], other["recommendation_type"]) == ("DEMO-ACT-02", "alternative")
        assert "المنعطف الأخير" in best["reasons"][0]
        assert "٢٤٬٠٠٠ ريال" in other["difference_note"] and "٥ أيام" in other["difference_note"]
        assert best["constraint_checks"]["budget"]["status"] == "unknown"
        assert "٣٢٬٠٠٠ ريال" in best["constraint_checks"]["budget"]["note"]
        assert best["constraint_checks"]["availability"]["status"] == "met"
        assert "١٢ يومًا" in best["constraint_checks"]["availability"]["note"]
        assert [row["provider_id"] for row in match(start_in_days=8)["recommendations"]] == ["DEMO-ACT-02"]
        assert match(budget_sar=25_000)["status_run"] == "no_suitable_match"


def test_scope_preserves_grounded_exclusions_and_conditions(tmp_path):
    import json
    from pathlib import Path
    from backend.tests.fake_model import DemoModel
    from agent.service import AgentService
    from backend.app.db.database import session
    from matching.repository import DEFAULT_FIXTURES

    class ScopedModel(DemoModel):
        def analyze(self, request, catalog):
            return {
                'project_type': 'action_film', 'city': 'Jeddah', 'delivery_preference': 'specialists',
                'unmapped_requirements': ['تأمين مسؤولية مدنية', 'عبارة غير موجودة'],
                'requirements': [{'service_code': code, 'source': 'explicit', 'state': state,
                                  'evidence_quote': quote} for code, state, quote in (
                    ('film.editing', 'proposed', 'أحتاج مونتاج'),
                    ('film.cinematography', 'excluded', 'ما نبي تصوير'),
                    ('film.color_grading', 'conditional', 'تصحيح الألوان لو بقي مبلغ'),
                    ('film.music_composition', 'proposed', 'عبارة غير موجودة'),
                )],
            }

    path = str(tmp_path / 'scope-demo.sqlite')
    # An older v1 database: narrower state CHECK, no evidence_quote, legacy alias codes.
    legacy_schema = Path(__file__).with_name('fixtures').joinpath('schema_v1.sql').read_text(encoding='utf-8').replace(
        "'completed','excluded','conditional'", "'completed'").replace('  evidence_quote TEXT,\n', '')
    fixture = json.loads(Path(DEFAULT_FIXTURES).read_text(encoding='utf-8'))
    with session(path) as conn:
        conn.executescript(legacy_schema)
        conn.executemany('INSERT INTO services VALUES (?,?)', [(s['code'], s['label_ar']) for s in fixture['catalog']])
        conn.execute("INSERT INTO projects(id,description_ar,created_at) VALUES ('P-DOC-001','قديم','2026-01-01')")
        conn.execute("INSERT INTO requirements_project(project_id,service_code,origin,state) "
                     "VALUES ('P-DOC-001','production.film','explicit','confirmed')")
        conn.execute("INSERT INTO providers(id,name,city,model_delivery) VALUES ('PROV-011C','مونتير (تجريبي)','Jeddah','specialist')")
        conn.execute("INSERT INTO services_provider VALUES ('PROV-011C','editing.film')")
        conn.execute("INSERT INTO projects_portfolio VALUES ('PF-011C-01','PROV-011C','مونتاج (تجريبي)','action_film','specialist',2024)")
        conn.execute("INSERT INTO services_portfolio VALUES ('PF-011C-01','editing.film')")
    app = create_app(db_path=path)
    app.state.service.agent_service = AgentService(ScopedModel())
    with TestClient(app) as client:
        description = 'أحتاج مونتاج. ما نبي تصوير. تصحيح الألوان لو بقي مبلغ. تأمين مسؤولية مدنية.'
        response = client.post('/api/projects/analyze', json={'description': description})
        assert response.status_code == 201, response.text
        proposal = response.json()
        assert proposal['unmapped_requirements'] == ['تأمين مسؤولية مدنية']
        rows = {row['code']: row for row in proposal['requirements']}
        assert set(rows) == {'film.editing', 'film.cinematography', 'film.color_grading'}
        assert rows['film.cinematography']['evidence_quote'] == 'ما نبي تصوير'
        assert rows['film.color_grading']['state'] == 'conditional'
        endpoint = f"/api/projects/{proposal['project_id']}"
        blocked = client.put(endpoint + '/requirements', json={
            'requirements': [{'code': 'film.cinematography', 'state': 'confirmed'}],
        })
        assert blocked.status_code == 422
        # The out-of-catalog request cannot disappear: confirming needs the user's explicit decision.
        pending = client.put(endpoint + '/requirements', json={
            'requirements': [{'code': 'film.editing', 'state': 'confirmed'}],
        })
        assert pending.status_code == 409
        assert pending.json()['error']['code'] == 'unmapped_requirements_pending'
        assert pending.json()['error']['details'] == ['تأمين مسؤولية مدنية']
        confirmed = client.put(endpoint + '/requirements', json={
            'requirements': [{'code': 'film.editing', 'state': 'confirmed'}],
            'unmapped_decision': 'search_supported_only',
        })
        assert confirmed.status_code == 200
        assert {row['state'] for row in confirmed.json()['requirements']} == {'confirmed', 'excluded', 'conditional'}
        result = client.post(endpoint + '/match').json()
        assert result['status_run'] == 'completed'
        # ...and it stays in the result and in the stored copy, with the user's decision.
        kept = [{'text': 'تأمين مسؤولية مدنية', 'status': 'not_searched'}]
        assert result['unmapped_requirements'] == kept
        assert client.get(f"/api/matching-runs/{result['run_id']}").json()['result']['unmapped_requirements'] == kept
        assert [row['service_code'] for row in result['confirmed_requirements']] == ['film.editing']
        criteria = result['recommendations'][0]['score_criteria']
        assert sum(row['points'] for row in criteria) == 100
        assert app.state.service.repo.get_project('P-DOC-001')['requirements']
