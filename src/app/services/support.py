# app/services/support.py
# ------------------------------------------------------------
# Support tickets: a client (dashboard "Contact support") or a guest who cannot log in (/support)
# writes a ticket; employees see the queue in /admin, answer and change the status.
#
#   topics:   loan / payment / login_biometrics / personal_info (change of profile data) / other
#   statuses: new -> in_progress (an employee answered or took it) -> closed
#   a client can answer their own open ticket; a closed ticket is read-only for the client,
#   the client may close it (question solved) and reopen it later (it goes back to "new")
#   a new ticket -> optional Telegram message to the staff (app/services/notify.py)
#
# Who may call what is checked one layer up (app/api/support.py).
# ------------------------------------------------------------
from datetime import datetime

from app.db import support as storage
from app.services import notify
from app.services.errors import NotFoundError, RuleError

TOPICS = ("loan", "payment", "login_biometrics", "personal_info", "other")
STATUSES = ("new", "in_progress", "closed")
MESSAGE_MIN, MESSAGE_MAX = 5, 2000
SUBJECT_MAX = 120

BAD_TOPIC = "Unknown topic. Use: loan, payment, login_biometrics, personal_info, other"
BAD_STATUS = "Unknown status. Use: new, in_progress, closed"
BAD_MESSAGE = "Write a message (5 to 2000 characters)"
BAD_CONTACT = "Enter your name and an e-mail or phone to contact you"
CLOSED = "This ticket is closed"
NOT_FOUND = "Ticket not found"
ALREADY_OPEN = "This ticket is already open"
ALREADY_CLOSED = "This ticket is already closed"


def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _clean(text, low, high, error):
    # Trim, drop control characters (except line breaks), check the length.
    text = "".join(ch for ch in str(text or "") if ch.isprintable() or ch == "\n").strip()
    if not low <= len(text) <= high:
        raise RuleError(error, reason="bad_text")
    return text


def _topic(topic):
    topic = str(topic or "").strip().lower()
    if topic not in TOPICS:
        raise RuleError(BAD_TOPIC, reason="bad_topic")
    return topic


def _subject(subject, message):
    subject = " ".join(str(subject or "").split())[:SUBJECT_MAX]
    return subject or " ".join(message.split())[:60]


def _notify_new(ticket_id, topic, guest):
    who = "гость (без входа)" if guest else "клиент"
    notify.notify_staff(f"Новое обращение №{ticket_id} в поддержку, тема: {topic}, от: {who}. Ответить: /admin/support")


def create_client_ticket(client_id, topic, subject, message):
    topic = _topic(topic)
    message = _clean(message, MESSAGE_MIN, MESSAGE_MAX, BAD_MESSAGE)
    ticket_id = storage.create_ticket(client_id, None, None, topic, _subject(subject, message), message, now_text())
    _notify_new(ticket_id, topic, guest=False)
    return storage.get_ticket(ticket_id)


def create_guest_ticket(name, contact, topic, message):
    """The public form: a person who cannot log in (forgot everything, biometrics fail...)."""
    name = _clean(name, 2, 80, BAD_CONTACT)
    contact = _clean(contact, 5, 120, BAD_CONTACT)
    digits = sum(ch.isdigit() for ch in contact)
    if "@" not in contact and digits < 10:
        raise RuleError(BAD_CONTACT, reason="bad_contact")
    topic = _topic(topic or "login_biometrics")
    message = _clean(message, MESSAGE_MIN, MESSAGE_MAX, BAD_MESSAGE)
    ticket_id = storage.create_ticket(None, name, contact, topic, _subject("", message), message, now_text())
    _notify_new(ticket_id, topic, guest=True)
    return storage.get_ticket(ticket_id)


def get_ticket(ticket_id):
    ticket = storage.get_ticket(ticket_id)
    if ticket is None:
        raise NotFoundError(NOT_FOUND)
    ticket["replies"] = storage.list_replies(ticket_id)
    return ticket


def list_tickets(client_id=None, status=None, topic=None):
    if status:
        status = check_status(status)
    if topic:
        topic = _topic(topic)
    return storage.list_tickets(client_id=client_id, status=status, topic=topic)


def check_status(status):
    status = str(status or "").strip().lower()
    if status not in STATUSES:
        raise RuleError(BAD_STATUS, reason="bad_status")
    return status


def reply(ticket, author_role, employee_id, message):
    """Add a reply. An employee's reply moves a NEW ticket to in_progress. Returns the ticket with replies."""
    message = _clean(message, 1, MESSAGE_MAX, BAD_MESSAGE)
    if ticket["status"] == "closed" and author_role == "client":
        raise RuleError(CLOSED, reason="closed")
    new_status = "in_progress" if author_role == "employee" and ticket["status"] == "new" else None
    storage.add_reply(ticket["ticket_id"], author_role, employee_id, message, now_text(), new_status)
    return get_ticket(ticket["ticket_id"])


def set_status(ticket_id, status, employee_id):
    status = check_status(status)
    if not storage.set_status(ticket_id, status, employee_id, now_text()):
        raise NotFoundError(NOT_FOUND)
    return get_ticket(ticket_id)


def client_close(ticket):
    """The owner closes the ticket (the question is solved)."""
    if ticket["status"] == "closed":
        raise RuleError(ALREADY_CLOSED, reason="already_closed")
    storage.set_status_by_client(ticket["ticket_id"], "closed", now_text())
    return get_ticket(ticket["ticket_id"])


def client_reopen(ticket):
    """The owner reopens a closed ticket: it is "new" again, so it is back at the top of the staff queue."""
    if ticket["status"] != "closed":
        raise RuleError(ALREADY_OPEN, reason="already_open")
    storage.set_status_by_client(ticket["ticket_id"], "new", now_text())
    return get_ticket(ticket["ticket_id"])


def counts():
    return storage.count_by_status()
