# app/services/profile.py
# ------------------------------------------------------------
# The client's own profile (/profile, GET /api/me/profile, PATCH /api/me/contacts).
#   read-only:  everything from the registration (name, IIN, birth date, address, marital status,
#               jobs, documents, biometrics). A change goes through support (topic "personal_info"):
#               an employee checks the documents first.
#   editable:   phone and e-mail only (the e-mail is also the login, so it must be unique).
# Nothing personal is written to the log by this module (app/api/profile.py logs only field names).
# ------------------------------------------------------------
import re
import sqlite3

from app.db import database, search
from app.face_auth import storage as face_storage
from app.services.errors import ServiceError, RuleError

BAD_PHONE = "Enter a phone number: 10 to 15 digits, for example +7 701 123 45 67"
BAD_EMAIL = "Enter a valid e-mail, for example name@mail.kz"
EMAIL_TAKEN = "This e-mail is already used by another account"
NOTHING = "Send a new phone or e-mail"
EMAIL_RE = re.compile(r"^[^@\s]{1,64}@[^@\s]+\.[^@\s]{2,}$")
PHONE_RE = re.compile(r"^\+?[\d\s()-]{10,24}$")


class ConflictError(ServiceError):
    """The value is already taken by another record -> 409."""
    status_code = 409


def get_profile(client_id):
    client = database.get_client(client_id)
    if client is None:
        return None
    iin = client.pop("iin")
    client["iin_masked"] = search.mask_iin(iin)
    client["employment"] = [{k: job[k] for k in ("employer_name", "position", "monthly_income")}
                            for job in database.get_employment(client_id)]
    client["total_monthly_income"] = database.get_total_income(client_id)
    # Only the type of each document (the file path stays on the server).
    client["documents"] = [{"document_id": d["document_id"], "doc_type": d["doc_type"]}
                           for d in database.get_documents(client_id)]
    client["has_biometrics"] = bool(face_storage.get_references(client_id))
    client["editable"] = ["phone", "email"]
    # When an employee last changed the data (client card, after a "personal_info" ticket), or None.
    client["updated_by_staff_at"] = database.last_client_change(client_id)
    return client


def clean_phone(phone):
    phone = " ".join(str(phone or "").split())
    digits = sum(ch.isdigit() for ch in phone)
    if not PHONE_RE.match(phone) or not 10 <= digits <= 15:
        raise RuleError(BAD_PHONE, reason="bad_phone")
    return phone


def clean_email(email):
    email = str(email or "").strip().lower()
    if len(email) > 120 or not EMAIL_RE.match(email):
        raise RuleError(BAD_EMAIL, reason="bad_email")
    return email


def update_contacts(client_id, phone=None, email=None):
    """Change the phone and/or the e-mail. Returns (profile, changed field names)."""
    if phone is None and email is None:
        raise RuleError(NOTHING, reason="empty")
    current = database.get_client(client_id)
    changes = {}
    if phone is not None:
        phone = clean_phone(phone)
        if phone != current["phone"]:
            changes["phone"] = phone
    if email is not None:
        email = clean_email(email)
        if email != current["email"]:
            if database.email_owner(email) not in (None, client_id):
                raise ConflictError(EMAIL_TAKEN, reason="email_taken")
            changes["email"] = email
    if changes:
        try:
            database.update_client_contacts(client_id, **changes)
        except sqlite3.IntegrityError:          # two requests at the same moment
            raise ConflictError(EMAIL_TAKEN, reason="email_taken")
    return get_profile(client_id), sorted(changes)
