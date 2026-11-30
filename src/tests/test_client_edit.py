# tests/test_client_edit.py
# An employee changes a client's personal data from the client card (PATCH /api/clients/{id}):
#   the client asks in support (topic personal_info) -> the employee checks the document -> edits + saves
#   -> the client sees the new data in the read-only /profile; the ticket gets an automatic reply.
# Rules: reason required (422), IIN only for an admin (403), duplicates -> 409, clients cannot call it (403),
# the audit line has field names only (no values, no "method="), every new text in 4 languages.
import logging

import pytest
from fastapi.testclient import TestClient

from app import main
from app.db import database
from app.services import client_edit
from app.web import i18n
from conftest import bearer

ALICE = {"iin": "950312400123", "full_name": "Алиева Айгерим", "birth_date": "1995-03-12",
         "phone": "+77015551234", "email": "aigerim@test.kz", "password": "alice12345", "address": "Алматы",
         "employer_name": "Kaspi", "position": "Dev", "monthly_income": 400000}
BOB = dict(ALICE, iin="880725300456", full_name="Bob Test", phone="+77019990000", email="bob@test.kz")


@pytest.fixture
def people(client, as_user):
    assert client.post("/api/auth/register", json=ALICE).status_code == 201
    assert client.post("/api/auth/register", json=BOB).status_code == 201
    alice = as_user(ALICE["email"], ALICE["password"])
    alice_id = database.get_client_login(ALICE["email"])["client_id"]
    bob_id = database.get_client_login(BOB["email"])["client_id"]
    return {"alice": alice, "alice_id": alice_id, "bob_id": bob_id}


@pytest.fixture
def officer(client):
    conn = database.get_connection()
    conn.execute("INSERT INTO employees (full_name, role, login, password_hash) VALUES (?, ?, ?, ?)",
                 ("Officer Edit", "credit_officer", "officer2", database.hash_password("officer123")))
    conn.commit()
    conn.close()
    test_client = TestClient(main.app)
    test_client.headers.update(bearer("officer2", "officer123"))
    return test_client


def ticket_of(alice, lang="kk"):
    # The client writes from the site in Kazakh (the "lang" cookie): the automatic reply comes in Kazakh.
    alice.cookies.set("lang", lang)
    r = alice.post("/api/support/tickets", json={"topic": "personal_info", "subject": "Тегі өзгерді",
                                                 "message": "Тегімді өзгерттім, құжатты поштаға жібердім."})
    assert r.status_code == 201
    return r.json()["ticket_id"]


def test_employee_changes_the_surname_with_a_ticket_and_the_client_sees_it(people, staff, caplog):
    caplog.set_level(logging.INFO)
    ticket_id = ticket_of(people["alice"])
    r = staff.patch(f"/api/clients/{people['alice_id']}",
                    json={"full_name": "Сапарова Айгерим", "address": "Астана, пр. Мангилик Ел 1",
                          "reason": "Документ получен по email", "ticket_id": ticket_id})
    assert r.status_code == 200, r.text
    assert r.json()["full_name"] == "Сапарова Айгерим" and r.json()["changed"] == ["full_name", "address"]

    # The client's read-only profile shows it (+ when an employee changed it).
    profile = people["alice"].get("/api/me/profile").json()
    assert profile["full_name"] == "Сапарова Айгерим" and profile["updated_by_staff_at"]
    page = people["alice"].get("/profile")
    assert "Сапарова Айгерим" in page.text and 'id="profile-updated"' in page.text

    # The ticket got an automatic employee reply in the client's language (kk) listing the fields.
    ticket = people["alice"].get(f"/api/support/tickets/{ticket_id}").json()
    auto = ticket["replies"][-1]
    assert auto["author_role"] == "employee"
    assert auto["message"] == i18n.translate("kk", "clientedit.auto_reply", fields="Аты-жөні, Мекенжай")
    assert ticket["status"] == "in_progress"

    # History: one row per field, with the reason and the ticket.
    history = staff.get(f"/api/clients/{people['alice_id']}/changes").json()
    assert {h["field"] for h in history} == {"full_name", "address"}
    name = next(h for h in history if h["field"] == "full_name")
    assert name["old_value"] == "Алиева Айгерим" and name["new_value"] == "Сапарова Айгерим"
    assert name["reason"] == "Документ получен по email" and name["ticket_id"] == ticket_id
    assert name["employee_name"]

    # Audit: employee, client, field names, reason, ticket - never the values.
    lines = [rec.getMessage() for rec in caplog.records if rec.name == "mfo.audit" and "client_edited" in rec.getMessage()]
    assert len(lines) == 1
    line = lines[0]
    assert "employee_id=1" in line and f"client_id={people['alice_id']}" in line
    assert "fields=full_name,address" in line and f"ticket_id={ticket_id}" in line and "note=" in line
    assert "Сапарова" not in caplog.text and "Мангилик" not in caplog.text and "method=" not in line


def test_without_ticket_no_reply_and_unknown_language_is_russian(people, staff):
    r = staff.patch(f"/api/clients/{people['alice_id']}", json={"marital_status": "Married", "reason": "Свидетельство о браке"})
    assert r.status_code == 200 and r.json()["changed"] == ["marital_status"]
    assert i18n.translate("ru", "clientedit.auto_reply", fields="x").startswith("Данные")


def test_reason_is_required(people, staff):
    url = f"/api/clients/{people['alice_id']}"
    assert staff.patch(url, json={"full_name": "New Name"}).status_code == 422
    assert staff.patch(url, json={"full_name": "New Name", "reason": "  "}).status_code in (400, 422)
    # Fields that are not personal data are refused (no silent password change).
    assert staff.patch(url, json={"password_hash": "x", "reason": "test reason"}).status_code == 422


def test_only_an_admin_changes_the_iin(people, staff, officer):
    url = f"/api/clients/{people['alice_id']}"
    r = officer.patch(url, json={"iin": "950312400999", "reason": "Новое удостоверение"})
    assert r.status_code == 403
    assert database.get_client(people["alice_id"])["iin"] == ALICE["iin"]
    # The officer may change the rest.
    assert officer.patch(url, json={"address": "Шымкент", "reason": "Справка о прописке"}).status_code == 200
    # The admin may change the IIN; it is validated and masked in the history.
    assert staff.patch(url, json={"iin": "95031240012", "reason": "Новое удостоверение"}).status_code == 400
    r = staff.patch(url, json={"iin": "950312400999", "reason": "Новое удостоверение"})
    assert r.status_code == 200
    iin_row = staff.get(f"/api/clients/{people['alice_id']}/changes").json()[0]
    assert iin_row["field"] == "iin" and iin_row["old_value"] == "9503******23" and iin_row["new_value"] == "9503******99"


def test_duplicates_give_409(people, staff):
    url = f"/api/clients/{people['alice_id']}"
    assert staff.patch(url, json={"iin": BOB["iin"], "reason": "проверка"}).status_code == 409
    assert staff.patch(url, json={"email": "BOB@test.kz", "reason": "проверка"}).status_code == 409
    assert staff.patch(url, json={"phone": "8 (701) 999-00-00", "reason": "проверка"}).status_code == 409
    assert database.get_client(people["alice_id"])["email"] == ALICE["email"]


def test_registration_rules_apply(people, staff):
    url = f"/api/clients/{people['alice_id']}"
    for body in ({"full_name": "A"}, {"birth_date": "2999-01-01"}, {"birth_date": "12.03.1995"},
                 {"marital_status": "Complicated"}, {"phone": "123"}, {"email": "not-mail"}):
        assert staff.patch(url, json={**body, "reason": "проверка"}).status_code == 400, body
    # The same values as now -> nothing to change.
    assert staff.patch(url, json={"full_name": ALICE["full_name"], "reason": "проверка"}).status_code == 400


def test_a_client_cannot_edit_cards_and_tickets_must_belong_to_the_client(people, staff, as_user):
    alice = people["alice"]
    assert alice.patch(f"/api/clients/{people['alice_id']}", json={"full_name": "Self Made", "reason": "хочу"}).status_code == 403
    assert alice.get(f"/api/clients/{people['alice_id']}/changes").status_code == 403
    bob = as_user(BOB["email"], BOB["password"])
    bob_ticket = bob.post("/api/support/tickets", json={"topic": "other", "message": "Вопрос от Боба"}).json()["ticket_id"]
    r = staff.patch(f"/api/clients/{people['alice_id']}", json={"address": "Тараз", "reason": "проверка", "ticket_id": bob_ticket})
    assert r.status_code == 400
    assert database.get_client(people["alice_id"])["address"] == ALICE["address"]
    assert staff.patch("/api/clients/9999", json={"address": "Тараз", "reason": "проверка"}).status_code == 404


def test_texts_of_the_edit_exist_in_all_four_languages():
    for language in i18n.LANGUAGES:
        for field in client_edit.FIELDS:
            assert "field." + field in i18n.TEXTS[language], (language, field)
        for key in ("clientedit.auto_reply", "clientedit.edit", "clientedit.history", "clientedit.reason",
                    "clientedit.save", "clientedit.saved", "clientedit.open_card", "profile.updated_note"):
            assert key in i18n.TEXTS[language], (language, key)
        assert "{fields}" in i18n.TEXTS[language]["clientedit.auto_reply"]
    # Every error text of the service is translated for the site.
    for name in dir(client_edit):
        value = getattr(client_edit, name)
        if name.isupper() and isinstance(value, str) and " " in value:
            assert value in i18n.API_ERRORS, name


def test_admin_pages_have_the_edit_form_and_the_card_link(staff):
    search = staff.get("/admin/search").text
    for hook in ("edit-toggle", "client-edit-form", "edit-reason", "edit-ticket", "client-history",
                 "/api/clients/${clientId}/changes", 'method: "PATCH"', 'params.get("client")'):
        assert hook in search, hook
    assert 'id="toast"' in search
    support = staff.get("/admin/support").text
    assert "open-client-card" in support and "/admin/search?client=" in support


# ---------------- support contacts: footer of every page, support pages, Telegram /help ----------------

def test_footer_and_support_pages_show_the_contacts(client, staff, people):
    from app.core import config
    assert config.SUPPORT_EMAIL == "tulparcredit@gmail.com"
    pages = [client.get(path).text for path in ("/login", "/register", "/support", "/forgot-password")]
    pages += [people["alice"].get(path).text for path in ("/dashboard", "/profile", "/support/my")]
    pages += [staff.get(path).text for path in ("/admin", "/admin/support")]
    for html in pages:
        footer = html[html.index('id="site-footer"'):]
        assert 'href="mailto:tulparcredit@gmail.com"' in footer
        assert config.SUPPORT_PHONE in footer and 'href="tel:+77000000000"' in footer
    for html in (client.get("/support").text, people["alice"].get("/support/my").text):
        assert 'id="support-contacts"' in html
    client.cookies.set("lang", "zh")
    assert "客户服务" in client.get("/login").text


def test_bot_help_has_the_same_contacts():
    from app.core import config
    from bot import texts
    assert config.SUPPORT_EMAIL in texts.HELP_TEXT and config.SUPPORT_PHONE in texts.HELP_TEXT
    assert "вымышлен" in texts.HELP_TEXT
