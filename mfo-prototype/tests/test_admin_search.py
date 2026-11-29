# tests/test_admin_search.py
# Employee panel: search by full name / ID / IIN / phone / e-mail (app/db/search.py),
# applications and loans in the same search, portfolio analytics cards, roles
# (admin can do everything; credit_officer cannot delete clients or reset biometrics),
# and the Telegram /find uses the same name search.
import pytest

from app.db import database
from conftest import bearer, face_token_for

NURBEK = {"iin": "990101300456", "full_name": "Нурбек Әлиев", "birth_date": "1999-01-01",
          "phone": "+7 (701) 555-12-34", "email": "nurbek@mail.kz", "password": "nur12345",
          "employer_name": "Kaspi", "position": "Dev", "monthly_income": 400000}
ALEXEY = dict(NURBEK, iin="880202400111", full_name="Алексей Ёлкин", phone="+77075550000",
              email="alexey@test.kz")


@pytest.fixture
def people(client, as_user):
    ids = []
    for person in (NURBEK, ALEXEY):
        r = client.post("/api/auth/register", json=person)
        assert r.status_code == 201
        ids.append(r.json()["user_id"])
    nurbek = as_user(NURBEK["email"], NURBEK["password"])
    app = nurbek.post("/api/applications", json={"client_id": ids[0], "requested_amount": 150000, "term_months": 6,
                                                  "purpose": "кофейня", "face_token": face_token_for(ids[0])}).json()
    return {"ids": ids, "app": app}


@pytest.fixture
def officer(client):
    # A credit officer (not admin), added straight into the table like an administrator would.
    from fastapi.testclient import TestClient

    from app import main
    conn = database.get_connection()
    conn.execute("INSERT INTO employees (full_name, role, login, password_hash) VALUES (?, ?, ?, ?)",
                 ("Officer Test", "credit_officer", "officer", database.hash_password("officer123")))
    conn.commit()
    conn.close()
    test_client = TestClient(main.app)
    test_client.headers.update(bearer("officer", "officer123"))
    return test_client


def search(staff, q):
    r = staff.get("/api/clients", params={"q": q})
    assert r.status_code == 200
    return r.json()


def test_search_by_name_any_case_cyrillic_and_kazakh(people, staff):
    assert [c["full_name"] for c in search(staff, "НУРБЕК")] == [NURBEK["full_name"]]
    assert [c["full_name"] for c in search(staff, "әлиев")] == [NURBEK["full_name"]]
    # ё and е are the same letter for the search
    assert [c["full_name"] for c in search(staff, "елкин")] == [ALEXEY["full_name"]]


def test_search_by_id_iin_phone_email(people, staff):
    nurbek_id = people["ids"][0]
    assert search(staff, f"#{nurbek_id}")[0]["client_id"] == nurbek_id
    by_iin = search(staff, NURBEK["iin"])
    assert by_iin[0]["matched_by"] == "iin" and by_iin[0]["client_id"] == nurbek_id
    assert search(staff, "87015551234")[0]["client_id"] == nurbek_id          # other phone format
    assert search(staff, "555-12-34")[0]["matched_by"] == "phone"
    assert search(staff, "nurbek@")[0]["matched_by"] == "email"
    assert search(staff, "nobody-like-this") == []


def test_iin_is_masked_and_partial_iin_finds_nothing(people, staff):
    found = search(staff, "Нурбек")[0]
    assert found["iin_masked"] == "9901******56" and "iin" not in found
    assert NURBEK["iin"] not in staff.get("/api/clients", params={"q": "Нурбек"}).text
    assert search(staff, "990101") == []                  # a part of an IIN is not enough


def test_list_without_query_is_unchanged(people, staff):
    assert len(staff.get("/api/clients").json()) == 2


def test_clients_cannot_search(people, as_user, client):
    nurbek = as_user(NURBEK["email"], NURBEK["password"])
    assert nurbek.get("/api/clients", params={"q": "Алексей"}).status_code == 403
    assert nurbek.get("/api/search", params={"q": "Алексей"}).status_code == 403
    assert client.get("/api/search", params={"q": "Алексей"}).status_code == 401


def test_global_search_finds_applications_and_loans(people, staff):
    r = staff.get("/api/search", params={"q": "нурбек"}).json()
    assert len(r["clients"]) == 1 and len(r["applications"]) == 1
    assert r["applications"][0]["iin_masked"] == "9901******56"
    loan_id = people["app"]["loan_id"]
    assert loan_id and r["loans"][0]["loan_id"] == loan_id
    assert staff.get("/api/search", params={"q": "кофейня"}).json()["applications"][0]["purpose"] == "кофейня"


def test_portfolio_analytics(people, staff, officer):
    r = staff.get("/api/analytics/portfolio")
    assert r.status_code == 200
    body = r.json()
    assert body["clients"]["count"] == 2 and body["applications"]["total"] == 1 and body["loans"]["count"] == 1
    assert set(body["support"]) == {"new", "in_progress", "closed"}
    assert officer.get("/api/analytics/portfolio").status_code == 200


def test_roles_admin_vs_credit_officer(people, staff, officer, client):
    alexey_id = people["ids"][1]
    # a credit officer works with applications and search ...
    assert officer.get("/api/search", params={"q": "Алексей"}).status_code == 200
    assert officer.get("/api/applications").status_code == 200
    # ... but cannot delete clients or reset biometrics
    assert officer.delete(f"/api/clients/{alexey_id}").status_code == 403
    assert officer.post(f"/api/clients/{alexey_id}/reset-biometrics").status_code == 403
    # the admin can
    assert staff.post(f"/api/clients/{alexey_id}/reset-biometrics").json()["client_id"] == alexey_id
    assert staff.post("/api/clients/99999/reset-biometrics").status_code == 404
    assert staff.delete(f"/api/clients/{alexey_id}").status_code in (200, 204)


def test_reset_biometrics_removes_references_and_is_audited(client, staff, fake_engine, caplog):
    import logging

    from app.face_auth import storage
    from test_face import CLIENT, enroll
    token = enroll(client).json()["enrollment_token"]
    client_id = client.post("/api/auth/register", json=dict(CLIENT, enrollment_token=token)).json()["user_id"]
    assert storage.get_references(client_id)
    caplog.set_level(logging.INFO)
    r = staff.post(f"/api/clients/{client_id}/reset-biometrics")
    assert r.status_code == 200 and r.json()["removed_references"] > 0
    assert storage.get_references(client_id) == []
    assert "biometrics_reset" in caplog.text


def test_bot_find_uses_the_same_search(people):
    from bot import service
    found = service.search_clients_by_name("НУРБЕК")
    assert [i["full_name"] for i in found["items"]] == [NURBEK["full_name"]]
    assert service.search_clients_by_name("елкин")["total"] == 1
    assert service.search_clients_by_name(NURBEK["iin"]) is None        # the bot never searches by IIN


def test_admin_is_split_into_pages_with_a_side_menu(staff, client):
    # /admin (statistics), /admin/search, /admin/applications, /admin/support: one side menu on every page.
    from app.core import security
    client.cookies.set(security.COOKIE_NAME, staff.headers["Authorization"].split()[1])
    markers = {
        "/admin": ('id="report-cards"', "/api/analytics/portfolio"),
        "/admin/search": ('id="search-q"', "/api/search", 'id="client-drawer"', "reset-biometrics"),
        "/admin/applications": ('id="waiting"', 'id="apps"', 'id="loans"', "/decision"),
        "/admin/support": ('id="ticket-filter"', 'id="topic-filter"', 'id="tickets"', "personal_info"),
    }
    for path, wanted in markers.items():
        page = client.get(path)
        assert page.status_code == 200, path
        for href in ("/admin", "/admin/search", "/admin/applications", "/admin/support"):
            assert f'href="{href}"' in page.text, (path, href)
        assert 'aria-current="page"' in page.text
        for marker in wanted:
            assert marker in page.text, (path, marker)


def test_admin_pages_need_an_employee(client):
    for path in ("/admin", "/admin/search", "/admin/applications", "/admin/support"):
        r = client.get(path, follow_redirects=False)
        assert r.status_code == 303 and r.headers["location"] == "/login"