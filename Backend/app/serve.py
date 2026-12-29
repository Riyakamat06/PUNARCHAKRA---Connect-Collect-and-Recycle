"""
serve.py  -  one-link demonstration server.

Mounts the API under /api and serves the built frontend (Frontend/dist) from the same
port, so the whole system opens from one link: http://localhost:8000

Run from the Backend folder (after "npm run build" in the Frontend folder):
    uvicorn app.serve:app --port 8000

The frontend build calls the API at /api (see Frontend/.env.production). Uploaded photos
are served at /api/uploads/... by the API itself. Set FRONTEND_DIST to use another folder.
"""
import os
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.main import app as api_app

DIST = Path(os.getenv("FRONTEND_DIST", Path(__file__).resolve().parents[2] / "Frontend" / "dist"))

app = FastAPI(title="PickWise (API + frontend)")
app.mount("/api", api_app)

if (DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")


@app.get("/{path:path}", include_in_schema=False)
def frontend(path: str):
    """Serve a built file if it exists, otherwise index.html (React handles the route)."""
    index = DIST / "index.html"
    if not index.exists():
        return JSONResponse(status_code=503, content={
            "success": False, "code": "FRONTEND_NOT_BUILT",
            "message": "Run 'npm run build' in the Frontend folder first.", "details": {}})
    target = (DIST / path).resolve()
    if path and target.is_file() and DIST.resolve() in target.parents:
        return FileResponse(target)
    return FileResponse(index)
