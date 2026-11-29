# tests/test_support.py
# Support tickets (app/api/support.py, app/services/support.py, app/db/support.py):
# a client writes from the dashboard, a guest who cannot log in uses the public form,
# an employee sees the queue, answers and changes the status. Optional Telegram notice to the staff.
import logging
import types

import pytest

from app.core import config
from app.services import notify

CLIENT = {"iin": "900101300333", "full_name": "Support Client", "birth_date": "1990-01-01",
          "phone": "+77010000033", "email": "support@test.kz", "password": "sup12345",
          "employer_name": "Halyk", "position": "Dev", "monthly_income": 300000}
OTHER = dict(CLIENT, iin="900101300444", email="other-sup@test.kz", phone="+77010000044")


@pytest.fixture
def alice(client, as_user):
    assert client.post("/api/auth/register", json=CLIENT).status_code == 201
    return as_user(CLIENT["email"], CLIENT["password"])


@pytest.fixture
def bob(client, as_user):
    assert client.post("/api/auth/register", json=OTHER).status_code == 201
    return as_user(OTHER["email"], OTHER["password"])


def new_ticket(user, **extra):
    body = {"topic": "payment", "subject": "Kaspi QR", "message": "I paid but the status is Pending."}
    body.update(extra)
    return user.post("/api/support/tickets", json=body)


def test_client_creates_and_sees_only_own_tickets(alice, bob):
    r = new_ticket(alice)
    assert r.status_code == 201
    ticket = r.json()
    assert ticket["status"] == "new" and ticket["topic"] == "payment"
    new_ticket(bob, message="Bob has another question here.")
    mine = alice.get("/api/support/tickets").json()
    assert [t["ticket_id"] for t in mine] == [ticket["ticket_id"]]
    assert bob.get(f"/api/support/tickets/{ticket['ticket_id']}").status_code == 403


def test_validation(alice):
    assert new_ticket(alice, topic="crypto").status_code == 400
    assert new_ticket(alice, message="hi").status_code == 400


def test_employee_queue_reply_and_status(alice, staff):
    ticket_id = new_ticket(alice).json()["ticket_id"]
    queue = staff.get("/api/support/tickets?status=new").json()
    assert ticket_id in [t["ticket_id"] for t in queue]
    assert queue[0]["client_name"] == CLIENT["full_name"]

    reply = staff.post(f"/api/support/tickets/{ticket_id}/replies", json={"message": "We are checking it."})
    assert reply.status_code == 201 and reply.json()["status"] == "in_progress"     # new -> in_progress

    seen = alice.get(f"/api/support/tickets/{ticket_id}").json()
    assert [r["author_role"] for r in seen["replies"]] == ["employee"]
    assert alice.post(f"/api/support/tickets/{ticket_id}/replies", json={"message": "Thank you very much"}).status_code == 201

    assert staff.post(f"/api/support/tickets/{ticket_id}/status", json={"status": "closed"}).json()["status"] == "closed"
    assert staff.get("/api/support/tickets?status=new").json() == []
    # a closed ticket: the client cannot write into it any more
    assert alice.post(f"/api/support/tickets/{ticket_id}/replies", json={"message": "One more thing"}).status_code == 400
    assert staff.post(f"/api/support/tickets/{ticket_id}/status", json={"status": "maybe"}).status_code == 400


def test_client_cannot_change_status_and_employee_cannot_create(alice, staff):
    ticket_id = new_ticket(alice).json()["ticket_id"]
    assert alice.post(f"/api/support/tickets/{ticket_id}/status", json={"status": "closed"}).status_code == 403
    assert new_ticket(staff).status_code == 403


def test_anonymous_needs_login_for_tickets(client):
    assert client.get("/api/support/tickets").status_code == 401
    assert client.post("/api/support/tickets", json={"topic": "loan", "message": "hello there"}).status_code == 401


def test_public_form_without_login(client, staff):
    r = client.post("/api/support/public", json={"name": "Aliya", "contact": "aliya@mail.kz",
                                                 "message": "I forgot my password and the face check fails."})
    assert r.status_code == 201
    body = r.json()
    assert set(body) == {"ticket_id", "status", "topic"} and body["topic"] == "login_biometrics"
    ticket = staff.get(f"/api/support/tickets/{body['ticket_id']}").json()
    assert ticket["client_id"] is None and ticket["guest_contact"] == "aliya@mail.kz"
    # a guest ticket is not visible to any client
    assert client.get(f"/api/support/tickets/{body['ticket_id']}").status_code == 401


def test_public_form_needs_a_contact(client):
    r = client.post("/api/support/public", json={"name": "X", "contact": "abc", "message": "Please help me"})
    assert r.status_code == 400


def test_public_form_is_rate_limited(client):
    codes = [client.post("/api/support/public", json={"name": "Spam", "contact": "spam@test.kz",
                                                      "message": f"message number {i}"}).status_code
             for i in range(7)]
    assert codes[:5] == [201] * 5 and codes[-1] == 429


def test_public_contact_is_not_logged(client, caplog):
    caplog.set_level(logging.INFO)
    client.post("/api/support/public", json={"name": "Secret Name", "contact": "hidden@mail.kz",
                                             "message": "Please call me back."})
    assert "hidden@mail.kz" not in caplog.text and "Secret Name" not in caplog.text
    assert "support_ticket_created" in caplog.text


def test_notify_is_off_without_settings(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    sent = []
    monkeypatch.setattr(notify, "_send", lambda *a: sent.append(a))
    assert notify.notify_staff("hello", background=False) is False
    assert sent == []


def test_notify_sends_only_number_and_topic(alice, monkeypatch):
    fake_token = "12345678" + ":" + "A" * 35          # built here, so no token-like text is in the sources
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", fake_token)
    monkeypatch.setenv(config.TELEGRAM_STAFF_ENV, "111222333")
    monkeypatch.setenv("MFO_SUPPORT_TELEGRAM_NOTIFY", "1")
    sent = []
    monkeypatch.setattr(notify, "_send", lambda token, chat_id, text: sent.append((chat_id, text)))
    class RunNow:            # replaces threading.Thread ONLY inside notify.py: run the sending at once
        def __init__(self, target, args, daemon):
            self.target, self.args = target, args

        def start(self):
            self.target(*self.args)

    monkeypatch.setattr(notify, "threading", types.SimpleNamespace(Thread=RunNow))
    ticket_id = new_ticket(alice, message="My private story about money").json()["ticket_id"]
    assert len(sent) == 1
    chat_id, text = sent[0]
    assert str(chat_id) == "111222333" and f"№{ticket_id}" in text and "payment" in text
    assert "private story" not in text and CLIENT["email"] not in text


def test_notify_can_be_switched_off(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "12345678" + ":" + "B" * 35)
    monkeypatch.setenv(config.TELEGRAM_STAFF_ENV, "111222333")
    monkeypatch.setenv("MFO_SUPPORT_TELEGRAM_NOTIFY", "0")
    assert notify.notify_staff("x", background=False) is False


def test_support_pages(client, alice):
    page = client.get("/support")
    assert page.status_code == 200 and "/api/support/public" in page.text
    dashboard = alice.get("/dashboard").text
    assert 'href="/support/my"' in dashboard and 'id="ticket-form"' not in dashboard   # support has its own page
    assert 'id="support-fab"' in dashboard                                            # the round chat button
    mine = alice.get("/support/my").text
    assert 'id="ticket-form"' in mine and "/api/support/tickets" in mine and 'value="personal_info"' in mine
    assert 'id="support-fab"' in mine and 'href="#new-ticket"' in mine   # on its own page: to the form
    assert alice.get("/support", follow_redirects=False).headers["location"] == "/support/my"
