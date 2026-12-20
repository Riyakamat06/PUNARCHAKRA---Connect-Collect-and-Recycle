"""
main.py  -  the FastAPI application (Engine 3: Interface and Access).

START THE SERVER (from the backend folder):
    python -m app.db_setup                      once, to create the database
    uvicorn app.main:app --reload               then start the API

    Open http://127.0.0.1:8000/docs  -> an automatic page where every route can be tried.

ONE ERROR FORMAT
    Every error, from any route, is returned in the standard Gate 2 format:
        {"success": false, "code": "INVALID_WEIGHT", "message": "...", "details": {...}}
    DomainError carries its own code and HTTP status (see errors.py). Request
    bodies that FastAPI itself refuses (a missing field, text instead of a
    number) come back as code VALIDATION_ERROR with HTTP 400.
"""

import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .api import routes_admin, routes_auth, routes_dealer, routes_listing, routes_request
from .errors import DomainError
from .repository.errors import DatabaseRuleError, NotAllowedError, NotFoundError


def create_app() -> FastAPI:
    app = FastAPI(title="Punarchakra API",
                  description="Connect, collect and recycle: scrap pickup matching with search and ranking.",
                  version="1.0.0")

    # CORS: lets the React frontend (a different address, e.g. http://localhost:5173)
    # call this API from the browser. Without it the browser blocks every request.
    # Set FRONTEND_ORIGINS="http://localhost:5173,http://localhost:3000" to change the list.
    origins = os.environ.get("FRONTEND_ORIGINS", "http://localhost:5173,http://localhost:3000").split(",")
    app.add_middleware(CORSMiddleware, allow_origins=[o.strip() for o in origins],
                       allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, error: DomainError):
        return JSONResponse(status_code=error.http_status, content=error.to_dict())

    # Errors from Ananya's repository (Engine 1) in the same standard body.
    # The database trigger / CHECK / procedure message says what rule was broken.
    @app.exception_handler(NotFoundError)
    async def not_found_handler(request: Request, error: NotFoundError):
        return JSONResponse(status_code=404, content={"success": False, "code": "NOT_FOUND",
                                                      "message": str(error), "details": {}})

    @app.exception_handler(NotAllowedError)
    async def not_allowed_handler(request: Request, error: NotAllowedError):
        return JSONResponse(status_code=403, content={"success": False, "code": "ROLE_NOT_ALLOWED",
                                                      "message": str(error), "details": {}})

    @app.exception_handler(DatabaseRuleError)
    async def database_rule_handler(request: Request, error: DatabaseRuleError):
        return JSONResponse(status_code=409, content={"success": False, "code": "DATABASE_RULE",
                                                      "message": error.message,
                                                      "details": {"errno": error.errno}})

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(request: Request, error: RequestValidationError):
        fields = [{"field": ".".join(str(p) for p in e["loc"][1:]), "problem": e["msg"]}
                  for e in error.errors()]
        return JSONResponse(status_code=400, content={
            "success": False, "code": "VALIDATION_ERROR",
            "message": "Some fields are missing or have the wrong type.",
            "details": {"fields": fields}})

    for module in (routes_auth, routes_dealer, routes_listing, routes_request, routes_admin):
        app.include_router(module.router)

    # Uploaded listing photos are served from /uploads.
    upload_dir = Path(os.getenv("UPLOAD_DIR", "uploads"))
    upload_dir.mkdir(parents=True, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=upload_dir), name="uploads")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    return app


app = create_app()
