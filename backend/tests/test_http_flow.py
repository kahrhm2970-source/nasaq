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
