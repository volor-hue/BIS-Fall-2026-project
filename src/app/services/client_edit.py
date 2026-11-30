# app/services/client_edit.py
# ------------------------------------------------------------
# An EMPLOYEE changes a client's personal data from the client card (/admin/search, PATCH /api/clients/{id}).
# The usual flow: the client writes to support (topic "personal_info", e.g. "I changed my surname"),
# the employee asks for the document by e-mail, checks it, edits the card and saves it with a reason.
# The client sees the new data in the read-only /profile.
#
#   fields:   full_name, birth_date, address, marital_status, phone, email, iin
#   rules:    the same checks as at registration; IIN, e-mail and phone must not belong to another client (409)
#   who:      any employee; the IIN only an admin (checked one layer up, app/api/clients.py)
#   history:  one client_changes row per field (IIN / phone / e-mail stored MASKED), reason + ticket
#   ticket:   optional: it must be this client's ticket; an automatic employee reply lists the changed fields
# Nothing personal goes to the log from here (app/api/clients.py logs only the field names).
# ------------------------------------------------------------
import sqlite3
from datetime import date, datetime

from app.db import database, search
from app.db import support as support_storage
from app.services.errors import NotFoundError, RuleError
from app.services.profile import ConflictError, clean_email, clean_phone

FIELDS = ("full_name", "birth_date", "address", "marital_status", "phone", "email", "iin")
MARITAL = ("Single", "Married", "Divorced", "Widowed")
MASKED = ("iin", "phone", "email")

BAD_NAME = "Full name: 2 to 120 characters"
BAD_BIRTH = "Birth date: YYYY-MM-DD, a real date in the past"
BAD_ADDRESS = "Address: up to 200 characters"
BAD_MARITAL = "Marital status: Single, Married, Divorced or Widowed"
BAD_IIN = "IIN must contain exactly 12 digits"
BAD_REASON = "Write the reason of the change (3 to 300 characters)"
IIN_TAKEN = "This IIN belongs to another client"
EMAIL_TAKEN = "This e-mail is already used by another account"
PHONE_TAKEN = "This phone number belongs to another client"
NOTHING_CHANGED = "Nothing to change: the new values are the same"
BAD_TICKET = "The ticket does not belong to this client"
CLIENT_NOT_FOUND = "Client not found"


def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _text(value):
    return " ".join("".join(ch for ch in str(value or "") if ch.isprintable()).split())


def clean_value(field, value):
    """One field -> the value to store, or RuleError (the same rules as at registration)."""
    if field == "full_name":
        value = _text(value)
        if not 2 <= len(value) <= 120:
            raise RuleError(BAD_NAME, reason="bad_name")
        return value
    if field == "birth_date":
        value = str(value or "").strip()
        try:
            born = date.fromisoformat(value)
        except ValueError:
            raise RuleError(BAD_BIRTH, reason="bad_birth_date")
        if not date(1900, 1, 1) <= born < date.today():
            raise RuleError(BAD_BIRTH, reason="bad_birth_date")
        return born.isoformat()
    if field == "address":
        value = _text(value)
        if len(value) > 200:
            raise RuleError(BAD_ADDRESS, reason="bad_address")
        return value
    if field == "marital_status":
        value = str(value or "").strip()
        if value not in MARITAL:
            raise RuleError(BAD_MARITAL, reason="bad_marital")
        return value
    if field == "phone":
        return clean_phone(value)
    if field == "email":
        return clean_email(value)
    if field == "iin":
        value = str(value or "").strip()
        if len(value) != 12 or not value.isdigit():
            raise RuleError(BAD_IIN, reason="bad_iin")
        return value
    raise RuleError("Unknown field", reason="bad_field")


def _digits(text):
    return "".join(ch for ch in str(text or "") if ch.isdigit())


def mask(field, value):
    """The value as it is kept in the history: IIN / phone / e-mail masked, the rest as is."""
    if value in (None, ""):
        return ""
    value = str(value)
    if field == "iin":
        return search.mask_iin(value)
    if field == "phone":
        digits = _digits(value)
        return "*" * max(len(digits) - 2, 0) + digits[-2:]
    if field == "email":
        name, _, domain = value.partition("@")
        return name[:2] + "***@" + domain
    return value


def _check_unique(client_id, changes):
    if "iin" in changes and database.iin_owner(changes["iin"]) not in (None, client_id):
        raise ConflictError(IIN_TAKEN, reason="iin_taken")
    if "email" in changes and database.email_owner(changes["email"]) not in (None, client_id):
        raise ConflictError(EMAIL_TAKEN, reason="email_taken")
    if "phone" in changes:
        new = _digits(changes["phone"])[-10:]
        if any(other != client_id and _digits(phone)[-10:] == new for other, phone in database.client_phones()):
            raise ConflictError(PHONE_TAKEN, reason="phone_taken")


def check_ticket(client_id, ticket_id):
    if ticket_id is None:
        return None
    ticket = support_storage.get_ticket(ticket_id)
    if ticket is None or ticket["client_id"] != client_id:
        raise RuleError(BAD_TICKET, reason="bad_ticket")
    return ticket


def edit_client(client_id, values, employee_id, reason, ticket_id=None, reply_text=None):
    """values: {field: new value} (only the fields that were sent). Returns (client, changed field names).
    reply_text(language, fields) -> the text of the automatic support reply (built by the API layer,
    because the translations live in app/web/i18n.py)."""
    current = database.get_client(client_id)
    if current is None:
        raise NotFoundError(CLIENT_NOT_FOUND)
    reason = _text(reason)
    if not 3 <= len(reason) <= 300:
        raise RuleError(BAD_REASON, reason="bad_reason")
    ticket = check_ticket(client_id, ticket_id)
    changes = {}
    for field in FIELDS:
        if field in values and values[field] is not None:
            value = clean_value(field, values[field])
            if value != (current.get(field) or ""):
                changes[field] = value
    if not changes:
        raise RuleError(NOTHING_CHANGED, reason="nothing_changed")
    _check_unique(client_id, changes)
    history = [(field, mask(field, current.get(field)), mask(field, value)) for field, value in changes.items()]
    now = now_text()
    try:
        database.update_client_fields(client_id, changes, history, employee_id, reason, ticket_id, now)
    except sqlite3.IntegrityError:          # two requests at the same moment
        raise ConflictError(EMAIL_TAKEN if "email" in changes else IIN_TAKEN, reason="taken")
    changed = [field for field in FIELDS if field in changes]
    if ticket is not None and reply_text is not None:
        language = database.get_client_lang(client_id)
        new_status = "in_progress" if ticket["status"] == "new" else None
        support_storage.add_reply(ticket["ticket_id"], "employee", employee_id, reply_text(language, changed),
                                  now, new_status)
    return database.get_client(client_id), changed


def history(client_id):
    if database.get_client(client_id) is None:
        raise NotFoundError(CLIENT_NOT_FOUND)
    return database.list_client_changes(client_id)
