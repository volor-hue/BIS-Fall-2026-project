# tests/test_profile_and_pages.py
# End-term, part 2:
#   * every page is on the new Tulpar layout (no base_legacy / Bootstrap) and every visible text is translated
#     (t() keys in all 4 languages, no hard-coded words in the HTML, no Russian strings in the page JavaScript)
#   * /profile: registration data read-only, only phone + e-mail editable (PATCH /api/me/contacts)
#   * support: topic personal_info, the client closes / reopens their own ticket, /support/my, filter by topic
#   * face check answers carry reason_code (texts in 4 languages), old databases get the new topic
import json
import logging
import os
import re
import sqlite3

import pytest

from app.face_auth import liveness, reasons
from app.services import support as support_service
from app.web import i18n

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATES = os.path.join(ROOT, "app", "web", "templates")
CLIENT = {"iin": "900101300555", "full_name": "Profile Client", "birth_date": "1990-01-01",
          "phone": "+77010000055", "email": "profile@test.kz", "password": "prof12345", "address": "Almaty",
          "employer_name": "Halyk", "position": "Dev", "monthly_income": 300000}
OTHER = dict(CLIENT, iin="900101300666", email="taken@test.kz", phone="+77010000066")


def templates():
    for name in sorted(os.listdir(TEMPLATES)) + ["components/ui.html"]:
        if name.endswith(".html"):
            yield name, open(os.path.join(TEMPLATES, name), encoding="utf-8").read()


@pytest.fixture
def alice(client, as_user):
    assert client.post("/api/auth/register", json=CLIENT).status_code == 201
    return as_user(CLIENT["email"], CLIENT["password"])


@pytest.fixture
def bob(client, as_user):
    assert client.post("/api/auth/register", json=OTHER).status_code == 201
    return as_user(OTHER["email"], OTHER["password"])


# ---------------- every page on the new layout, every text translated ----------------

def test_no_page_uses_the_old_bootstrap_layout():
    assert not os.path.exists(os.path.join(TEMPLATES, "base_legacy.html"))
    for name, text in templates():
        assert "base_legacy" not in text and "bootstrap" not in text.lower(), name
        for old_class in ("form-control", "d-none", "btn-outline-primary", "alert-danger", "col-md-", "form-select"):
            assert old_class not in text, (name, old_class)


def test_every_text_key_exists_in_all_four_languages():
    used = set()
    for _, text in templates():
        used |= set(re.findall(r"""\bt\(\s*["']([a-z_]+\.[\w.]+)["']""", text))
        used |= set(re.findall(r"""["']((?:admin|nav)\.[a-z_]+)["']""", text))   # keys kept in lists (menus)
    used |= {"topic." + topic for topic in support_service.TOPICS}
    used |= {"facereason." + code for code in reasons.CODES}
    used |= {"status." + status for status in support_service.STATUSES}
    for language in i18n.LANGUAGES:
        missing = sorted(key for key in used if key not in i18n.TEXTS[language])
        assert missing == [], (language, missing)
    # The same keys in all 4 files.
    keys = set(i18n.TEXTS["ru"])
    assert all(set(i18n.TEXTS[code]) == keys for code in i18n.LANGUAGES)


# Words that are names, not interface texts (they look the same in every language).
ALLOWED_WORDS = {"Tulpar", "TUL", "PAR", "ID", "Visa", "Mastercard", "Amex", "Mir", "UnionPay", "PayPal", "Kaspi",
                 "QR", "WeChat", "Pay", "CVV", "MM", "YY", "IVAN", "IVANOV"}     # IVAN IVANOV: name on a card example


def visible_text(html):
    """The HTML without Jinja code, comments, scripts and styles: what is left is text a person sees."""
    html = re.sub(r"{#.*?#}", " ", html, flags=re.S)
    html = re.sub(r"<!--.*?-->", " ", html, flags=re.S)
    html = re.sub(r"<(script|style)\b.*?</\1>", " ", html, flags=re.S)
    html = re.sub(r"{%.*?%}", " ", html, flags=re.S)
    html = re.sub(r"{{.*?}}", " ", html, flags=re.S)
    attributes = re.findall(r"""\b(?:placeholder|title|aria-label|alt)="([^"]*)\"""", html)
    html = re.sub(r"<[^>]*>", " ", html, flags=re.S)
    emails = r"[\w.+-]+@[\w-]+\.[\w.]+"            # an example e-mail in a placeholder is not a text
    return re.sub(emails, " ", html), [re.sub(emails, " ", a) for a in attributes]


def test_no_hard_coded_words_in_the_pages():
    # /styleguide is skipped: it is the developers' page and shows code examples on purpose.
    for name, text in templates():
        if name == "styleguide.html":
            continue
        body, attributes = visible_text(text)
        words = [w for w in re.findall(r"[A-Za-zА-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүҺһІі]{2,}", body + " " + " ".join(attributes))
                 if w not in ALLOWED_WORDS]
        assert words == [], (name, words[:10])


def test_page_javascript_has_no_russian_texts():
    # JS texts come from window.I18N via t(); Russian is allowed only in comments.
    for name, text in templates():
        for script in re.findall(r"<script\b[^>]*>(.*?)</script>", text, flags=re.S):
            code = re.sub(r"//[^\n]*", "", re.sub(r"/\*.*?\*/", "", script, flags=re.S))
            # Allowed: the Cyrillic brand name inside the Mir card logo, and the server prefix that is cut off.
            code = code.replace(">МИР<", "><").replace("/^Досрочно: /", "")
            assert not re.search(r"[А-Яа-яЁё]", code), (name, re.findall(r".{0,30}[А-Яа-яЁё]+.{0,30}", code)[:3])


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_new_pages_speak_every_language(client, alice, staff, language):
    texts = i18n.TEXTS[language]
    client.cookies.set("lang", language)
    assert str(texts["register.title"]) in client.get("/register").text
    for user in (alice, staff):
        user.cookies.set("lang", language)
    page = alice.get("/profile").text
    assert texts["profile.title"] in page and texts["profile.request_change"] in page
    page = alice.get("/support/my").text
    assert texts["support.new_request"] in page and texts["topic.personal_info"] in page
    page = alice.get("/face").text
    assert texts["face.title"] in page
    for path, key in (("/admin", "admin.stats_title"), ("/admin/search", "admin.search_title"),
                      ("/admin/applications", "admin.apps_title"), ("/admin/support", "support.queue")):
        assert texts[key] in staff.get(path).text, (language, path)


# ---------------- profile ----------------

def test_profile_page_is_read_only_with_masked_iin(alice):
    page = alice.get("/profile")
    assert page.status_code == 200
    assert CLIENT["iin"] not in page.text and "9001******55" in page.text           # masked IIN
    assert 'id="contacts-form"' in page.text and "/api/me/contacts" in page.text
    assert 'href="/support/my?topic=personal_info' in page.text
    assert 'name="full_name"' not in page.text and 'name="iin"' not in page.text    # no inputs for them
    data = alice.get("/api/me/profile").json()
    assert data["full_name"] == CLIENT["full_name"] and "iin" not in data and data["iin_masked"] == "9001******55"
    assert data["editable"] == ["phone", "email"] and data["employment"][0]["employer_name"] == "Halyk"
    assert "password_hash" not in data


def test_profile_needs_a_client(client, staff):
    assert client.get("/profile", follow_redirects=False).headers["location"] == "/login"
    assert client.get("/api/me/profile").status_code == 401
    assert staff.get("/api/me/profile").status_code == 403
    assert staff.patch("/api/me/contacts", json={"phone": "+77011112233"}).status_code == 403


def test_client_changes_phone_and_email_and_logs_in_with_the_new_email(client, alice, caplog):
    caplog.set_level(logging.INFO)
    r = alice.patch("/api/me/contacts", json={"phone": "+7 701 999 88 77", "email": "New.Mail@Test.kz"})
    assert r.status_code == 200
    assert r.json()["phone"] == "+7 701 999 88 77" and r.json()["email"] == "new.mail@test.kz"
    audit = [rec.getMessage() for rec in caplog.records if rec.name == "mfo.audit"]
    assert any("event=profile_contacts_changed" in line and "fields=email,phone" in line for line in audit)
    assert "new.mail@test.kz" not in caplog.text and "999 88 77" not in caplog.text      # never logged
    login = client.post("/login", data={"login": "new.mail@test.kz", "password": CLIENT["password"]},
                        follow_redirects=False)
    assert login.status_code == 303 and login.headers["location"] == "/dashboard"


def test_contacts_are_validated_and_the_email_must_be_free(alice, bob):
    assert alice.patch("/api/me/contacts", json={"phone": "12345"}).status_code == 400
    assert alice.patch("/api/me/contacts", json={"phone": "call me"}).status_code == 400
    assert alice.patch("/api/me/contacts", json={"email": "not-an-email"}).status_code == 400
    assert alice.patch("/api/me/contacts", json={}).status_code == 400
    taken = alice.patch("/api/me/contacts", json={"email": OTHER["email"].upper()})
    assert taken.status_code == 409
    assert alice.get("/api/me/profile").json()["email"] == CLIENT["email"]       # unchanged


@pytest.mark.parametrize("field,value", [("full_name", "Hacker"), ("iin", "111111111111"), ("address", "x"),
                                         ("birth_date", "2000-01-01"), ("marital_status", "Married")])
def test_other_profile_fields_cannot_be_changed(alice, field, value):
    r = alice.patch("/api/me/contacts", json={"phone": "+77010000099", field: value})
    assert r.status_code == 422
    data = alice.get("/api/me/profile").json()
    assert data["phone"] == CLIENT["phone"] and data["full_name"] == CLIENT["full_name"]


# ---------------- support: personal_info, close / reopen, pages ----------------

def test_personal_info_ticket_close_and_reopen(alice, bob, staff):
    created = alice.post("/api/support/tickets", json={"topic": "personal_info", "subject": "Address",
                                                       "message": "Please change my address to Astana."})
    assert created.status_code == 201
    ticket_id = created.json()["ticket_id"]
    assert bob.post(f"/api/support/tickets/{ticket_id}/close").status_code == 403         # not the owner
    assert staff.post(f"/api/support/tickets/{ticket_id}/close").status_code == 403       # staff uses /status
    assert alice.post(f"/api/support/tickets/{ticket_id}/reopen").status_code == 400      # it is open
    closed = alice.post(f"/api/support/tickets/{ticket_id}/close")
    assert closed.status_code == 200 and closed.json()["status"] == "closed"
    assert alice.post(f"/api/support/tickets/{ticket_id}/replies", json={"message": "one more"}).status_code == 400
    reopened = alice.post(f"/api/support/tickets/{ticket_id}/reopen")
    assert reopened.status_code == 200 and reopened.json()["status"] == "new"
    assert alice.post(f"/api/support/tickets/{ticket_id}/replies", json={"message": "one more"}).status_code == 201
    # Employees filter the queue by topic.
    assert [t["ticket_id"] for t in staff.get("/api/support/tickets?topic=personal_info").json()] == [ticket_id]
    assert staff.get("/api/support/tickets?topic=loan").json() == []
    assert staff.get("/api/support/tickets?topic=crypto").status_code == 400


def test_support_page_prefill_and_round_button(alice, client):
    assert client.get("/support/my", follow_redirects=False).headers["location"] == "/login"
    for path in ("/dashboard", "/profile", "/face"):
        assert 'id="support-fab"' in alice.get(path).text, path
    page = alice.get("/support/my?topic=personal_info&field=address").text
    assert "support.change_subject" in page and 'id="tickets"' in page and "'close'" in page and "'reopen'" in page


def test_old_database_gets_the_personal_info_topic(tmp_path, monkeypatch):
    # An mfo.db from before this change: CHECK without personal_info, with a ticket and a reply.
    from app.db import database, support as support_db

    path = str(tmp_path / "old.db")
    monkeypatch.setattr(database, "DB_FILE", path)
    database.init_db()
    conn = sqlite3.connect(path)
    conn.execute("PRAGMA foreign_keys = OFF")
    conn.executescript("""
        DROP TABLE support_tickets;
        CREATE TABLE support_tickets (ticket_id INTEGER PRIMARY KEY AUTOINCREMENT, client_id INTEGER,
            guest_name TEXT, guest_contact TEXT,
            topic TEXT NOT NULL CHECK (topic IN ('loan', 'payment', 'login_biometrics', 'other')),
            subject TEXT NOT NULL, message TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'in_progress', 'closed')),
            employee_id INTEGER, created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
            FOREIGN KEY (client_id) REFERENCES clients (client_id) ON DELETE CASCADE,
            FOREIGN KEY (employee_id) REFERENCES employees (employee_id) ON DELETE SET NULL);
        INSERT INTO support_tickets (guest_name, guest_contact, topic, subject, message, created_at, updated_at)
            VALUES ('Old', 'old@test.kz', 'other', 'Old', 'Old ticket text', 'x', 'x');
        INSERT INTO support_replies (ticket_id, author_role, message, created_at) VALUES (1, 'employee', 'Hi', 'x');
    """)
    conn.commit()
    conn.close()
    database.init_db()          # the upgrade
    database.init_db()          # and once more: nothing changes
    new_id = support_db.create_ticket(None, "N", "n@test.kz", "personal_info", "S", "Change my name", "now")
    assert support_db.get_ticket(new_id)["topic"] == "personal_info"
    assert len(support_db.list_replies(1)) == 1 and support_db.get_ticket(1)["subject"] == "Old"


# ---------------- face check: reason codes ----------------

@pytest.mark.parametrize("frames,code", [
    ([(0.0, 0.9)], "few_frames"),
    ([(0.0, 0.1)] * 6, "swapped_face"),
    ([(0.4, 0.9)] * 6, "wrong_way_right"),
    ([(-0.05, 0.9)] * 6, "no_turn_right"),
    ([(-0.4, 0.9)] * 6, "turn_ok_right"),
])
def test_every_liveness_result_has_a_reason_code(frames, code):
    step = liveness.check_step("right", 0.0, frames, turn_min=0.2, same_person_min=0.3, min_frames=3, mirrored=False)
    found, params = reasons.describe(step.reason)
    assert found == code, step.reason
    text = i18n.translate("en", "facereason." + found, **params)
    assert "{" not in text and re.search(r"[А-Яа-я]", text) is None


def test_other_face_texts_have_codes():
    assert reasons.describe(liveness.check_frontal(1.0)[1])[0] == "not_frontal"
    for text, code in [("лицо не найдено (снимок с камеры)", "no_face"),
                       ("в кадре 2 лица (кадр поворота) - в кадре должен быть один человек", "many_faces"),
                       ("это другой человек (сходство ниже порога)", "other_person"),
                       ("картинку не удалось прочитать (нужен JPG или PNG)", "bad_image"),
                       ("something new", None)]:
        assert reasons.describe(text)[0] == code
    result = reasons.annotate({"reason": "тот же человек", "steps": [{"reason": "поворот влево есть"}]})
    assert result["reason_code"] == "same_person" and result["steps"][0]["reason_code"] == "turn_ok_left"
    # The fixed texts of service.py / engine.py (they are copied here on purpose: change both together).
    for text in ("лицо не найдено. Сядьте лицом к камере, при хорошем свете", "в кадрах «смотрите прямо» разные лица",
                 "биометрия пройдена: лицо и повороты головы сохранены", "живой человек: оба поворота головы подтверждены",
                 "картинка слишком маленькая", "файл с фото не найден"):
        assert reasons.describe(text)[0] is not None, text
    source = open(os.path.join(ROOT, "app", "face_auth", "service.py"), encoding="utf-8").read()
    for text in ("лицо не найдено. Сядьте лицом к камере", "в кадрах «смотрите прямо» разные лица",
                 "это другой человек (сходство ниже порога)", "живой человек: оба поворота головы подтверждены"):
        assert text in source, text
