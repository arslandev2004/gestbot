"""Serves the built web app, so one address does everything and no CORS is needed.

The files hold no secrets and need no token; the Host and Origin checks still
apply. Build it with `npm run build` in frontend/.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.exceptions import HTTPException

DIST = Path(__file__).resolve().parents[4] / "frontend" / "dist"
RESERVED = ("api/", "ws/", "docs", "redoc", "openapi.json", "assets/")


def mount_frontend(app: FastAPI, dist: Path, port: int) -> None:
    if not (dist / "index.html").is_file():
        return
    policy = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
              f"connect-src 'self' ws://127.0.0.1:{port} ws://localhost:{port}; "
              "object-src 'none'; base-uri 'none'; frame-ancestors 'none'")
    headers = {"Content-Security-Policy": policy}
    app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    async def web_app(path: str):
        if path.startswith(RESERVED):
            raise HTTPException(404)
        if path == "favicon.svg":
            return FileResponse(dist / "favicon.svg", headers=headers)
        return FileResponse(dist / "index.html", headers=headers)  # the app routes itself
