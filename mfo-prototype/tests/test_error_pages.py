# tests/test_error_pages.py
# Error pages 404 / 403 / 500 (templates/error.html, handlers in app/main.py):
#   - a person in a browser (Accept: text/html) who opens a PAGE gets the Tulpar error page in their language;
#   - /api/*, /static/*, /docs and programs without text/html keep the JSON answer (nothing changes for the API);
#   - the 500 page never shows the error itself.
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from app import main
from app.web import i18n

BROWSER = {"accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}


@pytest.fixture
def test_routes(client):
    # Two pages that only the tests have: one says "no access", one crashes.
    def forbidden():
        raise HTTPException(403, "Forbidden")

    def crash():
        raise RuntimeError("secret detail of the crash")

    main.app.add_api_route("/test-only/forbidden", forbidden, include_in_schema=False)
    main.app.add_api_route("/test-only/crash", crash, include_in_schema=False)
    yield TestClient(main.app, raise_server_exceptions=False)
    main.app.router.routes[:] = [r for r in main.app.router.routes
                                 if not getattr(r, "path", "").startswith("/test-only/")]


def test_unknown_page_shows_the_404_page(client):
    r = client.get("/no-such-page", headers=BROWSER)
    assert r.status_code == 404
    assert r.headers["content-type"].startswith("text/html")
    assert 'id="error-page"' in r.text and 'data-code="404"' in r.text
    assert i18n.TEXTS["ru"]["errors.page.404_title"] in r.text
    assert 'href="/"' in r.text and 'id="error-support"' in r.text


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_404_page_speaks_every_language(client, language):
    client.cookies.set("lang", language)
    page = client.get("/no-such-page", headers=BROWSER).text
    texts = i18n.TEXTS[language]
    assert texts["errors.page.404_title"] in page and texts["errors.page.home"] in page


def test_api_and_programs_keep_json(client):
    r = client.get("/api/no-such-endpoint", headers=BROWSER)
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}
    r = client.get("/no-such-page")  # no text/html in Accept: a program, not a browser
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}
    r = client.get("/static/no-such-file.css", headers=BROWSER)
    assert r.status_code == 404 and "error-page" not in r.text


def test_api_401_is_still_json(client):
    r = client.get("/api/loans", headers=BROWSER)
    assert r.status_code == 401 and "detail" in r.json()


def test_403_page_offers_another_account(test_routes):
    r = test_routes.get("/test-only/forbidden", headers=BROWSER)
    assert r.status_code == 403 and 'data-code="403"' in r.text
    assert i18n.TEXTS["ru"]["errors.page.403_title"] in r.text
    assert 'id="error-login"' in r.text


def test_500_page_hides_the_error(test_routes):
    r = test_routes.get("/test-only/crash", headers=BROWSER)
    assert r.status_code == 500 and 'data-code="500"' in r.text
    assert i18n.TEXTS["ru"]["errors.page.500_title"] in r.text
    assert "secret detail" not in r.text and "Traceback" not in r.text


def test_500_for_a_program_is_json(test_routes):
    r = test_routes.get("/test-only/crash")
    assert r.status_code == 500 and r.json() == {"detail": "Internal Server Error"}


def test_other_codes_use_the_general_texts(client):
    # POST to a page that only has GET -> 405, the general "could not open the page" texts.
    r = client.post("/profile", headers=BROWSER)
    assert r.status_code == 405 and 'data-code="405"' in r.text
    assert i18n.TEXTS["ru"]["errors.page.other_title"] in r.text
