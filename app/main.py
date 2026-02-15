from __future__ import annotations

import os
from functools import lru_cache

import uvicorn
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.config import Settings
from app.db import (
    ALLOWED_STATUSES,
    BLOCKED_STATUSES,
    DBSnapshotManager,
    SUPPORTED_LIMITS,
    TIME_RANGES_SECONDS,
)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def validate_range(range_name: str) -> str:
    if range_name not in TIME_RANGES_SECONDS:
        raise HTTPException(status_code=400, detail="Unsupported range")
    return range_name


def validate_limit(limit: int) -> int:
    if limit not in SUPPORTED_LIMITS:
        raise HTTPException(status_code=400, detail="Unsupported limit")
    return limit


settings = get_settings()
db = DBSnapshotManager(settings=settings)

app = FastAPI(title="PiHoleStats", version="0.1.0")
templates = Jinja2Templates(directory=str(settings.project_root / "templates"))
app.mount("/static", StaticFiles(directory=settings.project_root / "static"), name="static")


@app.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/clients", status_code=302)


@app.get("/clients")
def clients(
    request: Request,
    range: str = Query(default="24h"),
    limit: int = Query(default=25),
):
    range_name = validate_range(range)
    limit_value = validate_limit(limit)
    warning = None

    try:
        clients_data = db.get_clients()
    except Exception as exc:  # noqa: BLE001
        clients_data = []
        warning = f"Unable to read Pi-hole database: {exc}"

    if not clients_data and not warning:
        warning = (
            "No client identifiers were found. Pi-hole privacy level may be masking clients."
        )

    return templates.TemplateResponse(
        request=request,
        name="clients.html",
        context={
            "page_title": "Stats Per Client",
            "clients": clients_data,
            "selected_range": range_name,
            "selected_limit": limit_value,
            "ranges": list(TIME_RANGES_SECONDS.keys()),
            "limits": SUPPORTED_LIMITS,
            "warning": warning,
        },
    )


@app.get("/clients/{client_id}")
def client_details(
    request: Request,
    client_id: str,
    range: str = Query(default="24h"),
    limit: int = Query(default=25),
):
    range_name = validate_range(range)
    limit_value = validate_limit(limit)
    warning = None

    try:
        clients_data = db.get_clients()
        blocked = db.get_top_domains(
            client_id=client_id,
            range_name=range_name,
            limit=limit_value,
            statuses=BLOCKED_STATUSES,
        )
        allowed = db.get_top_domains(
            client_id=client_id,
            range_name=range_name,
            limit=limit_value,
            statuses=ALLOWED_STATUSES,
        )
    except Exception as exc:  # noqa: BLE001
        clients_data = []
        blocked = []
        allowed = []
        warning = f"Unable to read Pi-hole database: {exc}"

    if not clients_data and not warning:
        warning = "No client identifiers were found. Pi-hole privacy level may be masking clients."

    return templates.TemplateResponse(
        request=request,
        name="client_details.html",
        context={
            "page_title": f"Client Stats: {client_id}",
            "clients": clients_data,
            "client_id": client_id,
            "selected_range": range_name,
            "selected_limit": limit_value,
            "ranges": list(TIME_RANGES_SECONDS.keys()),
            "limits": SUPPORTED_LIMITS,
            "blocked_rows": blocked,
            "allowed_rows": allowed,
            "warning": warning,
        },
    )


@app.get("/domains")
def domains(
    request: Request,
    range: str = Query(default="24h"),
    limit: int = Query(default=25),
):
    range_name = validate_range(range)
    limit_value = validate_limit(limit)
    warning = None

    try:
        domains_data = db.get_domains(range_name=range_name, limit=200)
    except Exception as exc:  # noqa: BLE001
        domains_data = []
        warning = f"Unable to read Pi-hole database: {exc}"

    if not domains_data and not warning:
        warning = "No domains found for the selected timeframe."

    return templates.TemplateResponse(
        request=request,
        name="domains.html",
        context={
            "page_title": "Stats Per Domain",
            "domains": domains_data,
            "selected_range": range_name,
            "selected_limit": limit_value,
            "ranges": list(TIME_RANGES_SECONDS.keys()),
            "limits": SUPPORTED_LIMITS,
            "warning": warning,
        },
    )


@app.get("/domains/{domain_name}")
def domain_details(
    request: Request,
    domain_name: str,
    range: str = Query(default="24h"),
    limit: int = Query(default=25),
):
    range_name = validate_range(range)
    limit_value = validate_limit(limit)
    warning = None

    try:
        domains_data = db.get_domains(range_name=range_name, limit=200)
        client_rows, summary = db.get_domain_client_stats(
            domain=domain_name,
            range_name=range_name,
            limit=limit_value,
        )
    except Exception as exc:  # noqa: BLE001
        domains_data = []
        client_rows = []
        summary = {
            "total_calls": 0,
            "allowed_calls": 0,
            "blocked_calls": 0,
            "allowed_pct": 0.0,
            "blocked_pct": 0.0,
        }
        warning = f"Unable to read Pi-hole database: {exc}"

    if not client_rows and not warning:
        warning = "No query data found for this domain in the selected timeframe."

    return templates.TemplateResponse(
        request=request,
        name="domain_details.html",
        context={
            "page_title": f"Domain Stats: {domain_name}",
            "domains": domains_data,
            "domain_name": domain_name,
            "selected_range": range_name,
            "selected_limit": limit_value,
            "ranges": list(TIME_RANGES_SECONDS.keys()),
            "limits": SUPPORTED_LIMITS,
            "client_rows": client_rows,
            "summary": summary,
            "warning": warning,
        },
    )


def run() -> None:
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=os.getenv("PIHOLESTATS_RELOAD", "0") == "1",
    )


if __name__ == "__main__":
    run()
