# app/web/i18n.py
# ------------------------------------------------------------
# Languages of the web pages: Russian (default) and Kazakh.
#
#   app/web/locales/ru.json, kk.json    one key -> one text, the SAME keys in both files
#   {{ t("login.title") }}              in a template (Jinja global, see templates.py)
#   t("pay.title_payment", {id: 5})     in JavaScript (static/app.js, texts come from window.I18N)
#   {name} in a text                    is replaced: t("x", name="Aigerim")
#
# The language is the "lang" cookie, set by GET /lang/ru or /lang/kk (app/web/pages.py).
# A missing Kazakh text falls back to Russian, a missing key shows the key itself
# (tests/test_frontend.py checks that every key used in the templates exists in both files).
# The REST API is NOT translated: it answers in English for programs.
# ------------------------------------------------------------
import json
import os

from jinja2 import pass_context

LOCALES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locales")
LANGUAGES = ("ru", "kk")
DEFAULT_LANGUAGE = "ru"
COOKIE_NAME = "lang"


def _load():
    texts = {}
    for code in LANGUAGES:
        with open(os.path.join(LOCALES_DIR, f"{code}.json"), encoding="utf-8") as handle:
            texts[code] = json.load(handle)
    return texts


TEXTS = _load()


def language_of(request):
    """The language of this request: the cookie if it is a known language, else Russian."""
    code = request.cookies.get(COOKIE_NAME) if request is not None else None
    return code if code in LANGUAGES else DEFAULT_LANGUAGE


def translate(language, key, **values):
    text = TEXTS[language].get(key) or TEXTS[DEFAULT_LANGUAGE].get(key) or key
    try:
        return text.format(**values) if values else text
    except (KeyError, IndexError, ValueError):
        return text


def text_for(request, key, **values):
    """For Python code (pages.py, error handlers): the text in the language of this request."""
    return translate(language_of(request), key, **values)


@pass_context
def t(context, key, **values):
    """Jinja: {{ t("login.title") }} in the language of the current request."""
    return translate(language_of(context.get("request")), key, **values)


@pass_context
def current_language(context):
    return language_of(context.get("request"))


@pass_context
def texts_for_js(context):
    """All texts of the current language merged over Russian, for window.I18N (use with |tojson)."""
    language = language_of(context.get("request"))
    return {**TEXTS[DEFAULT_LANGUAGE], **TEXTS[language]}


def safe_next(path):
    """Where /lang/... returns to: only a local path of this site (no open redirect)."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/"
    return path
