"""Run: uvicorn backend.app.main:app --reload"""
import logging
import mimetypes
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api.routes import router
from .db.database import DEFAULT_DB, ensure_demo_db
from .service import ApiError, MatchingService

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app(db_path: str = None, service: MatchingService = None) -> FastAPI:
    db_path = db_path or DEFAULT_DB
    app = FastAPI(title="CulturaMatch API", version="1.1")
    origins = [o.strip() for o in os.environ.get("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
    app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(ApiError)
    async def api_error_handler(request, exc: ApiError):
        return JSONResponse(status_code=exc.status, content=exc.to_dict())

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"error": {
            "code": "invalid_input", "message": "request body is invalid",
            "details": [{"loc": list(e["loc"]), "msg": e["msg"]} for e in exc.errors()]}})

    @app.exception_handler(Exception)
    async def unexpected_handler(request, exc: Exception):
        # Never return a traceback or raw upstream error to the client.
        logging.getLogger("nasaq.api").error("unhandled error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content={"error": {
            "code": "internal_error", "message": "unexpected server error"}})

    if service is None:
        ensure_demo_db(db_path)         # creates the DEMO db only if missing
        service = MatchingService(db_path)
    app.state.service = service
    app.include_router(router)
    if (FRONTEND_DIST / "index.html").is_file():
        mimetypes.add_type("image/webp", ".webp")
        app.mount("/", StaticFiles(directory=FRONTEND_DIST, html=True), name="frontend")
    return app


app = create_app()
