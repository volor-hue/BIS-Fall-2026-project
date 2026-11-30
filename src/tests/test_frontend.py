# tests/test_frontend.py
# The shared frontend base (docs/FRONTEND.md): CSS is served, both languages have the same texts,
# every text a page uses exists, the language switch is safe, statuses look the same in Jinja and JS.
import json
import os
import re

import pytest

from app.web import i18n
from app.web.templates import money

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(ROOT, "app", "web")
TEMPLATES = os.path.join(WEB, "templates")
MIGRATED = ["base.html", "login.html", "dashboard.html", "styleguide.html", "forgot_password.html", "support.html",
            "register.html", "face.html", "profile.html", "support_my.html", "admin_base.html", "admin.html",
            "admin_search.html", "admin_applications.html", "admin_support.html", "error.html"]
# Employee pages extend admin_base.html (side menu), which extends base.html.
ADMIN_PAGES = {"admin.html", "admin_search.html", "admin_applications.html", "admin_support.html"}


def read(*parts):
    return open(os.path.join(*parts), encoding="utf-8").read()


def template_sources():
    for folder, _, names in os.walk(TEMPLATES):
        for name in names:
            if name.endswith(".html"):
                yield name, read(folder, name)
    yield "app.js", read(WEB, "static", "app.js")


def test_css_and_js_are_served(client):
    css = client.get("/static/app.css")
    assert css.status_code == 200 and "text/css" in css.headers["content-type"]
    assert "--color-accent" in css.text          # the theme tokens are in the built file
    assert client.get("/static/app.js").status_code == 200


def test_both_languages_have_the_same_keys():
    ru, kk = json.loads(read(WEB, "locales", "ru.json")), json.loads(read(WEB, "locales", "kk.json"))
    assert set(ru) == set(kk), set(ru) ^ set(kk)
    assert all(value.strip() for value in ru.values()) and all(value.strip() for value in kk.values())
    # The same {placeholders} in both languages, otherwise a value disappears in one of them.
    for key in ru:
        assert set(re.findall(r"{(\w+)}", ru[key])) == set(re.findall(r"{(\w+)}", kk[key])), key


def test_every_text_used_in_a_page_exists():
    used = set()
    for _, text in template_sources():
        used |= set(re.findall(r"""\bt\(\s*["']([a-z_]+\.[A-Za-z_.]+)["']""", text))
    missing = sorted(key for key in used if key not in i18n.TEXTS["ru"])
    assert missing == [], missing


def test_every_status_has_a_text_and_the_same_colour_in_jinja_and_js():
    pattern = r'"([A-Za-z_ ]+)":\s*"(ok|warn|bad|info)"'
    jinja = dict(re.findall(pattern, read(TEMPLATES, "components", "ui.html")))
    js = dict(re.findall(pattern, read(WEB, "static", "app.js")))
    assert jinja and jinja == js
    for status in jinja:
        assert "status." + status in i18n.TEXTS["ru"], status


def test_language_switch_sets_cookie_and_changes_the_page(client):
    r = client.get("/lang/kk?next=/login", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"
    page = client.get("/login").text
    assert '<html lang="kk">' in page and i18n.translate("kk", "login.submit") in page
    client.get("/lang/ru")
    assert '<html lang="ru">' in client.get("/login").text


@pytest.mark.parametrize("target", ["//evil.example", "https://evil.example", "\\\\evil", "", "login"])
def test_language_switch_never_redirects_to_another_site(client, target):
    r = client.get("/lang/kk", params={"next": target}, follow_redirects=False)
    assert r.headers["location"] == "/"


def test_unknown_language_is_ignored(client):
    client.cookies.set("lang", "xx")
    assert '<html lang="ru">' in client.get("/login").text
    r = client.get("/lang/xx", follow_redirects=False)
    assert "lang=" not in r.headers.get("set-cookie", "")


def test_migrated_pages_use_the_new_base_without_bootstrap():
    for name in MIGRATED:
        text = read(TEMPLATES, name)
        assert "bootstrap" not in text.lower(), name
        if name in ADMIN_PAGES:
            assert '{% extends "admin_base.html" %}' in text, name
        elif name != "base.html":
            assert '{% extends "base.html" %}' in text, name
    assert "/static/app.css" in read(TEMPLATES, "base.html")


def test_imported_macros_get_the_language():
    # Without "with context" the macros would not know the request and always speak Russian.
    for name, text in template_sources():
        for line in re.findall(r"{%\s*import [^%]*%}", text):
            assert "with context" in line, f"{name}: {line}"


def test_styleguide_shows_every_component(client):
    page = client.get("/styleguide")
    assert page.status_code == 200
    for cls in ("btn btn-primary", "chip chip-bad", "alert alert-ok", "table-wrap", "input"):
        assert cls in page.text


def test_theme_is_chosen_before_css_and_the_toggle_is_everywhere(client):
    # Public pages share base.html, so the sun/moon control and the anti-flash script are on all of them.
    browser = {"accept": "text/html"}
    for path in ("/login", "/register", "/forgot-password", "/support", "/styleguide", "/no-such-page"):
        page = client.get(path, headers=browser).text
        assert 'id="theme-toggle"' in page, path
        assert "tulpar-theme" in page and "prefers-color-scheme" in page, path
        assert page.find("tulpar-theme") < page.find('href="/static/app.css"'), path
    css = read(WEB, "static", "app.css")
    # Tailwind drops the quotes: html[data-theme=dark]
    assert "html[data-theme=dark]" in css
    assert "qr-tile" in css and "repay-fill" in css and "empty-state" in css
    script = read(WEB, "static", "app.js")
    assert "function repayProgress" in script and 'role="progressbar"' in script
    assert "function donutChart" in script and "var(--color-" in script
    assert "function emptyState" in script


def test_dashboards_have_charts_progress_and_empty_states(client, as_user, staff):
    body = {"iin": "050101500999", "full_name": "Theme Client", "birth_date": "2005-01-01",
            "phone": "+77010000999", "email": "theme@test.kz", "password": "pass12345",
            "address": "Almaty", "employer_name": "Kaspi", "position": "Dev", "monthly_income": 300000}
    assert client.post("/api/auth/register", json=body).status_code == 201
    user = as_user(body["email"], body["password"])
    page = user.get("/dashboard").text
    assert 'id="chart-progress"' in page and 'id="chart-schedule"' in page
    assert "repayProgress(" in page and "focusApply" in page and "empty.apps_cta" in page
    assert 'class="qr-tile' in page
    admin = staff.get("/admin").text
    for element in ("chart-apps", "chart-debt", "chart-overdue", "chart-disbursed", "chart-support"):
        assert f'id="{element}"' in admin
    apps = staff.get("/admin/applications").text
    assert "repayProgress(" in apps and "empty.waiting_title" in apps and "action-stack" in apps
    assert "empty.admin_tickets_title" in staff.get("/admin/support").text
    mine = user.get("/support/my").text
    assert "empty.tickets_cta" in mine


def test_money_format_matches_the_js_helper():
    assert money(312450.5) == "312 450,5 ₸"
    assert money(37823.84) == "37 823,84 ₸"
    assert money(400000) == "400 000 ₸"
    assert money(None) == "—"
