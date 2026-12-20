"""Serve the quality console and Phase 14 API from one local FastAPI process."""
import mimetypes
from pathlib import Path

from fastapi.staticfiles import StaticFiles

from backend.investigate import create_app as create_investigation_app
from fastapi.responses import RedirectResponse


def create_app():
    app = create_investigation_app()
    ui = Path(__file__).resolve().parents[1] / "frontend" / "quality-console" / "src"
    if not (ui / "index.html").is_file():
        raise RuntimeError("Extract frontend/quality-console alongside backend first.")
    if any(getattr(r, "path", None) == "/console" for r in app.routes):
        raise RuntimeError("An existing /console route needs a different mount path.")
    # Some Windows installations associate .js with text/plain.
    mimetypes.add_type("text/javascript", ".js")
    mimetypes.add_type("font/woff", ".woff")
    app.mount("/console", StaticFiles(directory=ui, html=True), name="quality-console")

    @app.get("/", include_in_schema=False)
    def root():
        return RedirectResponse(url="/console/")

    return app