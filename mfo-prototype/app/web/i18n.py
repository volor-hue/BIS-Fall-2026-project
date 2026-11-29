# app/web/i18n.py
# ------------------------------------------------------------
# Languages of the web pages: Russian (default), Kazakh, English and Chinese (end-term: + en, zh).
#
#   app/web/locales/ru.json, kk.json, en.json, zh.json   one key -> one text, the SAME keys in every file
#   {{ t("login.title") }}              in a template (Jinja global, see templates.py)
#   t("pay.title_payment", {id: 5})     in JavaScript (static/app.js, texts come from window.I18N)
#   {name} in a text                    is replaced: t("x", name="Aigerim")
#
# The language is the "lang" cookie, set by GET /lang/ru | kk | en | zh (app/web/pages.py);
# without the cookie, the browser language (Accept-Language), else Russian.
# A missing text falls back to Russian, a missing key shows the key itself
# (tests/test_frontend.py and tests/test_i18n.py check that every key exists in every file).
# The REST API answers in English for programs. Only when the caller CHOSE a language
# (?lang=, the "lang" cookie of the site, or Accept-Language) the error "detail" is translated
# (api_language() + translate_detail(), used by the error handlers in app/main.py).
# ------------------------------------------------------------
import json
import os

from jinja2 import pass_context

LOCALES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "locales")
LANGUAGES = ("ru", "kk", "en", "zh")
DEFAULT_LANGUAGE = "ru"
COOKIE_NAME = "lang"
# <html lang="..."> for each language (Chinese: Simplified, mainland).
HTML_LANG = {"ru": "ru", "kk": "kk", "en": "en", "zh": "zh-CN"}


def _load():
    texts = {}
    for code in LANGUAGES:
        with open(os.path.join(LOCALES_DIR, f"{code}.json"), encoding="utf-8") as handle:
            texts[code] = json.load(handle)
    return texts


TEXTS = _load()


def from_accept_language(header):
    """'zh-CN,zh;q=0.9,en;q=0.8' -> 'zh' (the first known language by weight), or None."""
    choices = []
    for position, part in enumerate(str(header or "").split(",")[:20]):
        pieces = part.strip().split(";")
        code = pieces[0].strip().lower().split("-")[0]
        code = "kk" if code == "kz" else code
        weight = 1.0
        for piece in pieces[1:]:
            name, _, value = piece.strip().partition("=")
            if name == "q":
                try:
                    weight = float(value)
                except ValueError:
                    weight = 0.0
        if code in LANGUAGES and weight > 0:
            choices.append((-weight, position, code))
    return min(choices)[2] if choices else None


def language_of(request):
    """The language of this request: the cookie, else the browser language, else Russian."""
    if request is None:
        return DEFAULT_LANGUAGE
    code = request.cookies.get(COOKIE_NAME)
    if code in LANGUAGES:
        return code
    return from_accept_language(request.headers.get("accept-language")) or DEFAULT_LANGUAGE


def api_language(request):
    """For /api/* errors: the language the caller CHOSE (?lang=, cookie, Accept-Language), else None
    (None = keep the original English text, so programs and old clients see no change)."""
    code = request.query_params.get("lang")
    if code in LANGUAGES:
        return code
    code = request.cookies.get(COOKIE_NAME)
    if code in LANGUAGES:
        return code
    return from_accept_language(request.headers.get("accept-language"))


def translate_detail(detail, language):
    """An API error text in `language` (known texts only, see API_ERRORS); anything else unchanged."""
    if not language or not isinstance(detail, str) or detail not in API_ERRORS:
        return detail
    return translate(language, API_ERRORS[detail])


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
def html_language(context):
    """<html lang="..."> value: zh -> zh-CN."""
    return HTML_LANG[language_of(context.get("request"))]


def dictionary(language):
    """All texts of one language merged over Russian (missing texts -> Russian)."""
    return {**TEXTS[DEFAULT_LANGUAGE], **TEXTS.get(language, {})}


@pass_context
def texts_for_js(context):
    """All texts of the current language merged over Russian, for window.I18N (use with |tojson)."""
    return dictionary(language_of(context.get("request")))


def safe_next(path):
    """Where /lang/... returns to: only a local path of this site (no open redirect)."""
    if not path or not path.startswith("/") or path.startswith("//") or "\\" in path:
        return "/"
    return path


# API error text (as written in app/) -> key of its translation in locales/*.json.
# Only these exact texts are translated; tests/test_i18n.py checks that every key exists.
API_ERRORS = {
    "Too many requests. Please wait a minute and try again.": "errors.too_many_requests",
    "Not authenticated or token expired": "api.not_authenticated",
    "User no longer exists": "api.user_gone",
    "Session ended after a password change. Please log in again.": "api.session_revoked",
    "Only employees can do this": "api.employees_only",
    "Only an administrator can do this": "api.admin_only",
    "Access denied: this is another client's data": "api.other_client",
    "Wrong login or password": "api.wrong_login",
    "Client not found": "api.client_not_found",
    "Loan not found": "api.loan_not_found",
    "Payment not found": "api.payment_not_found",
    "Application not found": "api.application_not_found",
    "Ticket not found": "api.ticket_not_found",
    "Card not found": "api.card_not_found",
    "This payment is already paid": "api.already_paid",
    "Only pending manual applications can be decided": "api.only_pending_manual",
    "Client with this IIN or email already exists": "register.err_duplicate",
    "Face verification required. Open /face, pass the check, then submit again.": "api.face_required",
    "Face verification token is invalid, expired or already used. Please verify again.": "api.face_token_bad",
    "Face check is not available on the server right now. Try again later.": "api.face_unavailable",
    "The head-turn check is unknown, expired or already used. Start again.": "api.challenge_bad",
    "Биометрия не пройдена. Откройте /face и нажмите «Пройти биометрию».": "api.not_enrolled",
    "Пройдите биометрию: нажмите «Пройти биометрию» и следуйте подсказкам.": "api.bio_missing",
    "Биометрия устарела или уже использована. Пройдите её ещё раз.": "api.bio_expired",
    "Эта карта уже добавлена": "api.card_exists",
    "Only clients have saved payment cards": "api.cards_clients_only",
    "Card not found. Add a card or choose another method.": "api.card_missing",
    "This card has expired. Choose another card.": "api.card_expired",
    "Enter the PayPal e-mail": "api.paypal_email",
    "Online payment methods are only for the client who owns the loan": "api.online_owner_only",
    "Kaspi QR is only for the client who owns the loan": "api.kaspi_owner_only",
    "WeChat Pay is only for the client who owns the loan": "api.wechat_owner_only",
    "Kaspi QR is unknown, expired or already used. Show a new QR.": "api.kaspi_qr_bad",
    "WeChat Pay QR is unknown, expired or already used. Show a new QR.": "api.wechat_qr_bad",
    "Kaspi QR работает только для одного платежа. Выберите карту или PayPal.": "api.qr_single",
    "Оплата по QR работает только для одного платежа. Выберите карту или PayPal.": "api.qr_single",
    "Кредит уже полностью погашен": "api.loan_repaid",
    "Сначала оплатите просроченные платежи (вместе с пеней)": "api.overdue_first",
    "Срок действия в формате ММ/ГГ, например 08/29": "api.card_exp_format",
    "Месяц срока действия должен быть от 01 до 12": "api.card_exp_month",
    "Срок действия карты истёк": "api.card_exp_past",
    "Неверный срок действия": "api.card_exp_bad",
    "Укажите имя держателя карты (как на карте)": "api.card_holder",
    "Номер карты: от 12 до 19 цифр": "api.card_length",
    "Неверный номер карты (не проходит проверку Луна)": "api.card_luhn",
    "CVV: 3 цифры с обратной стороны карты": "api.cvv3",
    "CVV: 4 цифры с обратной стороны карты": "api.cvv4",
    "The password recovery is unknown, expired or already used. Start again.": "api.reset_bad",
    "Too many attempts. Start the password recovery again.": "api.reset_attempts",
    "The password must be at least 4 characters long": "api.password_short",
    "The passwords do not match": "api.password_mismatch",
    "This ticket is closed": "api.ticket_closed",
    "Write a message (5 to 2000 characters)": "api.message_length",
    "Enter your name and an e-mail or phone to contact you": "api.contact_required",
    "Unknown topic. Use: loan, payment, login_biometrics, personal_info, other": "api.bad_topic",
    "This ticket is already open": "api.ticket_already_open",
    "This ticket is already closed": "api.ticket_already_closed",
    "Only the client who wrote the ticket can do this; employees use /status": "api.ticket_owner_only",
    "Only clients have a profile here": "api.profile_clients_only",
    "Enter a phone number: 10 to 15 digits, for example +7 701 123 45 67": "api.bad_phone",
    "Enter a valid e-mail, for example name@mail.kz": "api.bad_email",
    "This e-mail is already used by another account": "api.email_taken",
    # Client card edit by an employee (app/services/client_edit.py, PATCH /api/clients/{id})
    "Full name: 2 to 120 characters": "api.bad_name",
    "Birth date: YYYY-MM-DD, a real date in the past": "api.bad_birth_date",
    "Address: up to 200 characters": "api.bad_address",
    "Marital status: Single, Married, Divorced or Widowed": "api.bad_marital",
    "IIN must contain exactly 12 digits": "api.bad_iin_12",
    "Write the reason of the change (3 to 300 characters)": "api.bad_reason",
    "This IIN belongs to another client": "api.iin_taken",
    "This phone number belongs to another client": "api.phone_taken",
    "Nothing to change: the new values are the same": "api.nothing_changed",
    "The ticket does not belong to this client": "api.bad_ticket",
    "Only an administrator can change the IIN": "api.iin_admin_only",
    "Send a new phone or e-mail": "api.contacts_empty",
    "Unknown status. Use: new, in_progress, closed": "api.bad_status",
    "Only clients create tickets here; employees answer them in /admin": "api.tickets_clients_only",
    "IIN must contain exactly 12 digits.": "register.err_iin",
    "Monthly income cannot be negative.": "register.err_income",
    "A client with this IIN or email already exists.": "register.err_duplicate",
    "Wrong login or password.": "login.wrong",
}
