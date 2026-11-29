# app/api/support.py
# ------------------------------------------------------------
# Support tickets (rules: app/services/support.py, SQL: app/db/support.py).
#   POST /api/support/tickets                    client: new ticket {topic, subject, message}
#   GET  /api/support/tickets?status=&topic=     client: own tickets; employee: the whole queue (filters)
#   GET  /api/support/tickets/{id}               owner or employee: the ticket with its replies
#   POST /api/support/tickets/{id}/replies       owner or employee: {message} (employee: new -> in_progress)
#   POST /api/support/tickets/{id}/status        employee: {status: new | in_progress | closed}
#   POST /api/support/tickets/{id}/close         owner client: the question is solved -> closed
#   POST /api/support/tickets/{id}/reopen        owner client: closed -> new (back in the staff queue)
#   topics: loan, payment, login_biometrics, personal_info (profile data change, see /profile), other
#   POST /api/support/public                     NO login (cannot log in): {name, contact, topic, message}
# ------------------------------------------------------------
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import ensure_own_client, require_employee, require_user
from app.core.logs import audit
from app.core.rate_limit import AUTH_LIMIT, SUBMIT_LIMIT, limiter
from app.db import database
from app.services import support
from app.web import i18n

router = APIRouter(tags=["support"])


class TicketIn(BaseModel):
    topic: str = Field(examples=["payment"])
    subject: str = Field("", max_length=200, examples=["Payment did not go through"])
    message: str = Field(max_length=4000, examples=["I paid with Kaspi QR but the status is still Pending."])


class PublicTicketIn(BaseModel):
    name: str = Field(max_length=200, examples=["Aliya"])
    contact: str = Field(max_length=200, examples=["aliya@mail.kz"])
    topic: str = Field("login_biometrics", examples=["login_biometrics"])
    message: str = Field(max_length=4000, examples=["I forgot my password and the face check does not pass."])


class ReplyIn(BaseModel):
    message: str = Field(max_length=4000, examples=["Thank you, we are checking it."])


class StatusIn(BaseModel):
    status: str = Field(examples=["in_progress"])


def _ticket_for(user, ticket_id):
    ticket = support.get_ticket(ticket_id)          # 404 if it does not exist
    if user["role"] != "employee":
        if ticket["client_id"] is None:
            raise HTTPException(403, "Access denied: this is another client's data")
        ensure_own_client(user, ticket["client_id"])
    return ticket


@router.post("/api/support/tickets", status_code=201)
@limiter.limit(SUBMIT_LIMIT)
def api_create_ticket(body: TicketIn, request: Request, user: dict = Depends(require_user)):
    if user["role"] != "client":
        raise HTTPException(403, "Only clients create tickets here; employees answer them in /admin")
    ticket = support.create_client_ticket(user["uid"], body.topic, body.subject, body.message)
    database.set_client_lang(user["uid"], i18n.language_of(request))   # for automatic replies
    audit("support_ticket_created", request, ticket_id=ticket["ticket_id"], topic=ticket["topic"],
          client_id=user["uid"])
    return ticket


@router.get("/api/support/tickets")
def api_list_tickets(status: Optional[str] = None, topic: Optional[str] = None, user: dict = Depends(require_user)):
    client_id = None if user["role"] == "employee" else user["uid"]
    return support.list_tickets(client_id=client_id, status=status, topic=topic)


@router.get("/api/support/tickets/{ticket_id}")
def api_get_ticket(ticket_id: int, user: dict = Depends(require_user)):
    return _ticket_for(user, ticket_id)


@router.post("/api/support/tickets/{ticket_id}/replies", status_code=201)
@limiter.limit(SUBMIT_LIMIT)
def api_reply(ticket_id: int, body: ReplyIn, request: Request, user: dict = Depends(require_user)):
    ticket = _ticket_for(user, ticket_id)
    employee_id = user["uid"] if user["role"] == "employee" else None
    result = support.reply(ticket, user["role"], employee_id, body.message)
    if user["role"] == "client":
        database.set_client_lang(user["uid"], i18n.language_of(request))
    audit("support_reply", request, ticket_id=ticket_id, author=user["role"])
    return result


@router.post("/api/support/tickets/{ticket_id}/status")
def api_set_status(ticket_id: int, body: StatusIn, request: Request, user: dict = Depends(require_employee)):
    result = support.set_status(ticket_id, body.status, user["uid"])
    audit("support_status", request, ticket_id=ticket_id, status=result["status"])
    return result


def _own_ticket(user, ticket_id):
    if user["role"] != "client":
        raise HTTPException(403, "Only the client who wrote the ticket can do this; employees use /status")
    return _ticket_for(user, ticket_id)


@router.post("/api/support/tickets/{ticket_id}/close")
def api_client_close(ticket_id: int, request: Request, user: dict = Depends(require_user)):
    result = support.client_close(_own_ticket(user, ticket_id))
    audit("support_status", request, ticket_id=ticket_id, status="closed", author="client")
    return result


@router.post("/api/support/tickets/{ticket_id}/reopen")
def api_client_reopen(ticket_id: int, request: Request, user: dict = Depends(require_user)):
    result = support.client_reopen(_own_ticket(user, ticket_id))
    audit("support_status", request, ticket_id=ticket_id, status="new", author="client")
    return result


@router.post("/api/support/public", status_code=201)
@limiter.limit(AUTH_LIMIT)
def api_public_ticket(body: PublicTicketIn, request: Request):
    # The name and contact are personal data: they are stored for the employee, never logged.
    try:
        ticket = support.create_guest_ticket(body.name, body.contact, body.topic, body.message)
    except support.RuleError as error:
        audit("support_public_failed", request, logging.WARNING, reason=error.reason)
        raise
    audit("support_ticket_created", request, ticket_id=ticket["ticket_id"], topic=ticket["topic"], guest=True)
    return {"ticket_id": ticket["ticket_id"], "status": ticket["status"], "topic": ticket["topic"]}
