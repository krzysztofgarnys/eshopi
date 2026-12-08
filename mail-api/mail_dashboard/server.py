"""Local read-only companion to the IMAP pilot."""
import logging
import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .mail_results import list_results

LOG = logging.getLogger(__name__)
HERE = Path(__file__).resolve().parent
HEADERS = {
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
}
app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1"])


@app.get("/")
def dashboard():
    return FileResponse(HERE / "mail_dashboard.html", media_type="text/html", headers=HEADERS)


@app.get("/dashboard.js")
def dashboard_script():
    return FileResponse(HERE / "mail_dashboard.js", media_type="text/javascript", headers=HEADERS)


@app.get("/api/mail-results")
def mail_results(response: Response):
    response.headers["Cache-Control"] = "no-store"
    path = os.environ.get("ESHOPI_DASHBOARD_DB_PATH", "/pilot-data/pilot.db")
    try:
        return list_results(path)
    except sqlite3.Error:
        LOG.warning("dashboard_db_unavailable")
        raise HTTPException(
            status_code=503,
            detail="Baza pilota jest niedostępna. Sprawdź, czy pilot został uruchomiony.",
            headers={"Cache-Control": "no-store"},
        ) from None
