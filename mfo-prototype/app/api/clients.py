# app/api/clients.py
# ------------------------------------------------------------
# Clients, their jobs (employment) and documents, and the list of employees.
#   public:    POST /api/clients (registration without a token in the answer)
#   employee:  list / search clients (?q=), list employees
#   employee:  PATCH /api/clients/{id} - change the personal data from the client card (reason required,
#              optional support ticket -> automatic reply); GET /api/clients/{id}/changes - the history
#   admin:     delete clients, change the IIN (a credit_officer gets 403, see require_admin in deps.py)
#   client:    only their own profile, jobs and documents (another client's -> 403)
# ------------------------------------------------------------
import logging
import re
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile

from app.api.deps import (authenticate, ensure_own_client, oauth2_scheme, require_admin, require_employee,
                          require_user)
from app.api.schemas import ClientEditIn, ClientIn, EmploymentIn
from app.core.logs import audit
from app.core.rate_limit import SUBMIT_LIMIT, limiter
from app.db import database, search
from app.services import client_edit, clients, documents
from app.services.errors import RuleError, ServiceError
from app.web import i18n

router = APIRouter()


# ---------- clients ----------
@router.post("/api/clients", tags=["clients"], status_code=201)
def api_create_client(body: ClientIn, request: Request):
    # PUBLIC: this is registration (like /api/auth/register, but without a token in the answer).
    try:
        client_id = clients.register_client(body.iin, body.full_name, body.birth_date, body.phone,
                                            body.address, body.email, body.password, body.marital_status,
                                            check_biometrics=False)
    except RuleError as error:
        audit("register_failed", request, logging.WARNING, via="api", reason=error.reason)
        raise HTTPException(400, error.detail)
    audit("register_ok", request, via="api", client_id=client_id)
    return database.get_client(client_id)


@router.get("/api/clients", tags=["clients"])
def api_list_clients(q: Optional[str] = Query(None, max_length=80), user: dict = Depends(require_employee)):
    # Without q: all clients (as before). With q: search by full name (part, any case, Cyrillic/Kazakh),
    # client ID, full IIN, phone or e-mail; the IIN is masked in the answer (app/db/search.py).
    if q is not None and q.strip():
        return search.search_clients(q)
    return database.get_clients()


@router.get("/api/clients/{client_id}", tags=["clients"])
def api_get_client(client_id: int, user: dict = Depends(require_user)):
    ensure_own_client(user, client_id)
    client = database.get_client(client_id)
    if client is None:
        raise HTTPException(404, "Client not found")
    client["total_monthly_income"] = database.get_total_income(client_id)
    return client


@router.delete("/api/clients/{client_id}", tags=["clients"])
def api_delete_client(client_id: int, request: Request, user: dict = Depends(require_admin)):
    clients.delete_client(client_id)
    audit("client_deleted", request, logging.WARNING, client_id=client_id)
    return {"deleted_client_id": client_id}


def _auto_reply_text(language, fields):
    """The automatic support reply after an edit, in the client's language (unknown -> Russian)."""
    language = language if language in i18n.LANGUAGES else i18n.DEFAULT_LANGUAGE
    names = ", ".join(i18n.translate(language, "field." + field) for field in fields)
    return i18n.translate(language, "clientedit.auto_reply", fields=names)


def _log_safe(text):
    # The reason is free text: hide anything that looks like an e-mail, IIN or phone before it is logged.
    text = re.sub(r"\S+@\S+", "***", str(text or ""))
    return re.sub(r"\d[\d\s()+-]{3,}\d", "***", text)


@router.patch("/api/clients/{client_id}", tags=["clients"])
@limiter.limit(SUBMIT_LIMIT)
def api_edit_client(client_id: int, body: ClientEditIn, request: Request, user: dict = Depends(require_employee)):
    # The client card in /admin/search: an employee changes the data after checking the document.
    # Any other field (password, created_at...) -> 422 (extra="forbid"). The IIN: only an admin.
    values = body.model_dump(exclude={"reason", "ticket_id"}, exclude_none=True)
    if "iin" in values:
        employee = database.get_employee(user["uid"])
        if employee is None or employee["role"] != "admin":
            audit("client_edit_failed", request, logging.WARNING, employee_id=user["uid"], client_id=client_id,
                  reason="iin_admin_only")
            raise HTTPException(403, "Only an administrator can change the IIN")
    try:
        client, changed = client_edit.edit_client(client_id, values, user["uid"], body.reason, body.ticket_id,
                                                  reply_text=_auto_reply_text)
    except ServiceError as error:
        audit("client_edit_failed", request, employee_id=user["uid"], client_id=client_id, reason=error.reason)
        raise
    # Only the NAMES of the fields (never the old or new values); "note" is the employee's reason.
    audit("client_edited", request, logging.WARNING, employee_id=user["uid"], client_id=client_id,
          fields=",".join(changed), note=_log_safe(body.reason), ticket_id=body.ticket_id or "-")
    client["total_monthly_income"] = database.get_total_income(client_id)
    client["changed"] = changed
    return client


@router.get("/api/clients/{client_id}/changes", tags=["clients"])
def api_client_changes(client_id: int, user: dict = Depends(require_employee)):
    # History of the card: field, old / new value (IIN, phone, e-mail masked), employee, reason, ticket, time.
    return client_edit.history(client_id)


# ---------- employment ----------
@router.post("/api/clients/{client_id}/employment", tags=["employment"], status_code=201)
def api_add_employment(client_id: int, body: EmploymentIn, user: dict = Depends(require_user)):
    ensure_own_client(user, client_id)
    employment_id = clients.add_employment(client_id, body.employer_name, body.position, body.monthly_income)
    return {"employment_id": employment_id, "client_id": client_id, **body.model_dump()}


@router.get("/api/clients/{client_id}/employment", tags=["employment"])
def api_list_employment(client_id: int, user: dict = Depends(require_user)):
    ensure_own_client(user, client_id)
    return database.get_employment(client_id)


# ---------- documents ----------
@router.post("/api/clients/{client_id}/documents", tags=["documents"], status_code=201)
@limiter.limit(SUBMIT_LIMIT)
def api_upload_document(request: Request, client_id: int, doc_type: str = Form("passport"),
                        file: UploadFile = File(...), token: Optional[str] = Depends(oauth2_scheme)):
    user = authenticate(request, token)   # inside: the limiter counts requests without a token too
    ensure_own_client(user, client_id)
    if database.get_client(client_id) is None:
        raise HTTPException(404, "Client not found")
    return documents.save_document(client_id, doc_type, file)


@router.get("/api/clients/{client_id}/documents", tags=["documents"])
def api_list_documents(client_id: int, user: dict = Depends(require_user)):
    ensure_own_client(user, client_id)
    return database.get_documents(client_id)


# ---------- employees ----------
@router.get("/api/employees", tags=["employees"])
def api_list_employees(user: dict = Depends(require_employee)):
    return database.get_employees()
