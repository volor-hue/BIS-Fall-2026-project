# tests/test_i18n.py
# Four interface languages (RU / KK / EN / ZH, app/web/i18n.py + app/web/locales/*.json):
# every key in every language, the switch to Chinese, /api/i18n, and API errors that stay
# English for programs but are translated when the caller chose a language.
import json
import os
import re

from markupsafe import escape

from app.web import i18n

LOCALES = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "web", "locales")
PLACEHOLDER = re.compile(r"\{(\w+)\}")
HAN = re.compile(r"[\u4e00-\u9fff]")


def load(language):
    with open(os.path.join(LOCALES, language + ".json"), encoding="utf-8") as f:
        return json.load(f)


def test_four_languages_with_the_same_keys_and_placeholders():
    assert i18n.LANGUAGES == ("ru", "kk", "en", "zh")
    files = {language: load(language) for language in i18n.LANGUAGES}
    ru = files["ru"]
    for language, texts in files.items():
        assert list(texts) == list(ru), language                      # same keys, same order
        for key, text in texts.items():
            assert text.strip(), (language, key)                       # no empty text
            assert set(PLACEHOLDER.findall(text)) == set(PLACEHOLDER.findall(ru[key])), (language, key)


def test_chinese_and_english_are_really_translated():
    zh, en, ru = load("zh"), load("en"), load("ru")
    assert HAN.search(zh["login.title"]) and HAN.search(zh["support.title"]) and HAN.search(zh["fp.title"])
    # no Russian left (lang.* = native names on the switcher "Рус", "Қаз"; sg.* = the Kazakh letters sample)
    for texts in (en, zh):
        assert not re.search("[А-Яа-я]", "".join(v for k, v in texts.items() if not k.startswith(("lang.", "sg."))))
    assert en["login.title"] != ru["login.title"]


def test_every_api_error_has_a_translation():
    for detail, key in i18n.API_ERRORS.items():
        for language in i18n.LANGUAGES:
            assert key in i18n.TEXTS[language], (detail, language, key)
    assert i18n.translate_detail("Wrong login or password", "zh") == load("zh")["api.wrong_login"]
    assert i18n.translate_detail("Some unknown text", "zh") == "Some unknown text"
    assert i18n.translate_detail("Wrong login or password", None) == "Wrong login or password"


def test_switch_to_chinese_sets_the_cookie_and_page_language(client):
    r = client.get("/lang/zh?next=/login", follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/login"
    assert "lang=zh" in r.headers["set-cookie"]
    page = client.get("/login")
    assert '<html lang="zh-CN">' in page.text
    assert load("zh")["login.title"] in page.text and load("zh")["login.forgot"] in page.text
    for code in ("ru", "kk", "en", "zh"):                       # the switcher shows all four languages
        assert f'href="/lang/{code}?next=' in page.text


def test_browser_language_is_used_without_a_cookie(client):
    page = client.get("/login", headers={"Accept-Language": "en-US,en;q=0.9,ru;q=0.5"})
    assert '<html lang="en">' in page.text and load("en")["login.title"] in page.text
    assert i18n.from_accept_language("zh-CN,zh;q=0.9") == "zh"
    assert i18n.from_accept_language("kz") == "kk"
    assert i18n.from_accept_language("de, fr;q=0.8") is None
    assert i18n.from_accept_language("ru;q=0, en;q=0.1") == "en"


def test_api_i18n_returns_one_dictionary(client):
    data = client.get("/api/i18n?lang=zh").json()
    assert data["lang"] == "zh" and data["languages"] == ["ru", "kk", "en", "zh"]
    assert data["messages"]["login.title"] == load("zh")["login.title"]
    assert set(data["messages"]) == set(load("ru"))
    assert client.get("/api/i18n?lang=xx").json()["lang"] == "ru"           # unknown -> default


def test_api_errors_are_english_unless_a_language_was_chosen(client):
    wrong = {"username": "nobody@test.kz", "password": "bad-password"}
    plain = client.post("/api/auth/login", data=wrong)
    assert plain.status_code == 401 and plain.json()["detail"] == "Wrong login or password"
    chinese = client.post("/api/auth/login?lang=zh", data=wrong)
    assert chinese.status_code == 401 and chinese.json()["detail"] == load("zh")["api.wrong_login"]
    assert chinese.headers.get("www-authenticate") == plain.headers.get("www-authenticate")   # headers kept
    kazakh = client.get("/api/auth/me", headers={"Accept-Language": "kk"})
    assert kazakh.status_code == 401 and HAN.search(kazakh.json()["detail"]) is None
    assert kazakh.json()["detail"] != client.get("/api/auth/me").json()["detail"]


def test_new_pages_render_in_every_language(client):
    for code in i18n.LANGUAGES:
        client.cookies.set("lang", code)
        for path, key in (("/forgot-password", "fp.title"), ("/support", "support.public_title")):
            page = client.get(path)
            assert page.status_code == 200 and str(escape(load(code)[key])) in page.text, (code, path)
