# app/api/admin.py
# ------------------------------------------------------------
# Employee panel (/admin) extras.
#   GET  /api/search?q=                         employee: clients + applications + loans in one search
#   GET  /api/analytics/portfolio               employee: portfolio numbers (app/services/analytics.py)
#                                               + clients count + support tickets by status
#   POST /api/clients/{client_id}/reset-biometrics   ADMIN only: delete the client's face references
#                                               (the client enrolls again on /face), written to audit.log
# GET /api/clients?q= (clients only) is in app/api/clients.py. The search itself: app/db/search.py
# (the same code is used by the Telegram bot /find).
# ------------------------------------------------------------
import logging

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from app.api.deps import require_admin, require_employee
from app.core import config
from app.core.logs import audit
from app.db import database, search
from app.face_auth import storage as face_storage
from app.services import analytics, support

router = APIRouter()


@router.get("/api/search", tags=["admin"])
def api_search(q: str = Query("", max_length=80), user: dict = Depends(require_employee)):
    found = search.search_applications_and_loans(q)
    return {"query": q.strip(), "clients": search.search_clients(q), **found}


@router.get("/api/analytics/portfolio", tags=["admin"])
def api_portfolio(user: dict = Depends(require_employee)):
    report = analytics.portfolio_report(config.demo_today())
    report["clients"] = {"count": len(database.get_clients())}
    report["support"] = support.counts()
    return report


@router.post("/api/clients/{client_id}/reset-biometrics", tags=["admin"])
def api_reset_biometrics(client_id: int, request: Request, user: dict = Depends(require_admin)):
    if database.get_client(client_id) is None:
        raise HTTPException(404, "Client not found")
    removed = face_storage.delete_references(client_id)
    audit("biometrics_reset", request, logging.WARNING, client_id=client_id, removed=removed)
    return {"client_id": client_id, "removed_references": removed}
