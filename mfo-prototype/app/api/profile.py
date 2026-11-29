# app/api/profile.py
# ------------------------------------------------------------
# The logged-in client's own profile (page: /profile, rules: app/services/profile.py).
#   GET   /api/me/profile     client: registration data (IIN masked), jobs, documents, biometrics
#   PATCH /api/me/contacts    client: {phone?, email?} - ONLY these two fields; any other field -> 422.
#                             Other data is changed through support (topic "personal_info").
# The audit line has only the NAMES of the changed fields, never the phone or the e-mail.
# ------------------------------------------------------------
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import require_user
from app.core.logs import audit
from app.core.rate_limit import SUBMIT_LIMIT, limiter
from app.services import profile

router = APIRouter(tags=["profile"])


class ContactsIn(BaseModel):
    # extra="forbid": {"full_name": ...} or {"iin": ...} is refused (422), not silently ignored.
    model_config = ConfigDict(extra="forbid")
    phone: Optional[str] = Field(None, max_length=40, examples=["+7 701 123 45 67"])
    email: Optional[str] = Field(None, max_length=120, examples=["new.mail@mail.kz"])


def _client_id(user):
    if user["role"] != "client":
        raise HTTPException(403, "Only clients have a profile here")
    return user["uid"]


@router.get("/api/me/profile")
def api_my_profile(user: dict = Depends(require_user)):
    data = profile.get_profile(_client_id(user))
    if data is None:
        raise HTTPException(404, "Client not found")
    return data


@router.patch("/api/me/contacts")
@limiter.limit(SUBMIT_LIMIT)
def api_my_contacts(body: ContactsIn, request: Request, user: dict = Depends(require_user)):
    client_id = _client_id(user)
    try:
        data, changed = profile.update_contacts(client_id, body.phone, body.email)
    except profile.ServiceError as error:
        audit("profile_contacts_failed", request, client_id=client_id, reason=error.reason)
        raise
    audit("profile_contacts_changed", request, client_id=client_id, fields=",".join(changed) or "none")
    return data
