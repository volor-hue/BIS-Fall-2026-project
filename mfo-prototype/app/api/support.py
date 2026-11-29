# app/api/support.py
# ------------------------------------------------------------
# Support tickets (rules: app/services/support.py, SQL: app/db/support.py).
#   POST /api/support/tickets                    client: new ticket {topic, subject, message}
#   GET  /api/support/tickets?status=            client: own tickets; employee: the whole queue (filter)
#   GET  /api/support/tickets/{id}               owner or employee: the ticket with its replies
#   POST /api/support/tickets/{id}/replies       owner or employee: {message} (employee: new -> in_progress)
#   POST /api/support/tickets/{id}/status        employee: {status: new | in_progress | closed}
#   POST /api/support/public                     NO login (cannot log in): {name, contact, topic, message}
# ------------------------------------------------------------
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field

from app.api.deps import ensure_own_client, require_employee, require_user
from app.core.logs import audit
from app.core.rate_limit import AUTH_LIMIT, SUBMIT_LIMIT, limiter
from app.services import support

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
    audit("support_ticket_created", request, ticket_id=ticket["ticket_id"], topic=ticket["topic"],
          client_id=user["uid"])
    return ticket


@router.get("/api/support/tickets")
def api_list_tickets(status: Optional[str] = None, user: dict = Depends(require_user)):
    client_id = None if user["role"] == "employee" else user["uid"]
    return support.list_tickets(client_id=client_id, status=status)


@router.get("/api/support/tickets/{ticket_id}")
def api_get_ticket(ticket_id: int, user: dict = Depends(require_user)):
    return _ticket_for(user, ticket_id)


@router.post("/api/support/tickets/{ticket_id}/replies", status_code=201)
@limiter.limit(SUBMIT_LIMIT)
def api_reply(ticket_id: int, body: ReplyIn, request: Request, user: dict = Depends(require_user)):
    ticket = _ticket_for(user, ticket_id)
    employee_id = user["uid"] if user["role"] == "employee" else None
    result = support.reply(ticket, user["role"], employee_id, body.message)
    audit("support_reply", request, ticket_id=ticket_id, author=user["role"])
    return result


@router.post("/api/support/tickets/{ticket_id}/status")
def api_set_status(ticket_id: int, body: StatusIn, request: Request, user: dict = Depends(require_employee)):
    result = support.set_status(ticket_id, body.status, user["uid"])
    audit("support_status", request, ticket_id=ticket_id, status=result["status"])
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
