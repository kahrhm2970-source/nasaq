"""Thin HTTP layer. All logic lives in service.py."""
from fastapi import APIRouter, Body, Request

router = APIRouter(prefix="/api")


@router.get("/health")
def health(request: Request):
    # Readiness only: never exposes the key or the model configuration details.
    return {"status": "ok", "agent": request.app.state.service.agent_status()}


@router.get("/catalog")
def catalog(request: Request):
    return request.app.state.service.catalog()


@router.post("/projects/analyze", status_code=201)
def analyze_project(request: Request, body: dict = Body(...)):
    return request.app.state.service.analyze_project(body)


@router.put("/projects/{project_id}/requirements")
def confirm_requirements(project_id: str, request: Request, body: dict = Body(...)):
    return request.app.state.service.confirm_requirements(project_id, body)


@router.post("/projects/{project_id}/match")
def run_match(project_id: str, request: Request):
    # Prototype: synchronous run. The run is stored as `running` first, then finalized.
    return request.app.state.service.run_match(project_id)


@router.get("/matching-runs/{run_id}")
def get_run(run_id: str, request: Request):
    return request.app.state.service.get_run(run_id)
