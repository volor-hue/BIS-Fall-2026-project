# app/web/pages.py
# ------------------------------------------------------------
# HTML pages (include_in_schema=False hides them from /docs).
# The forms use the SAME services as the API (app/services/), so the rules are the same.
# The page JavaScript then calls /api/* with the access_token cookie.
# Texts: in the language of the request (app/web/i18n.py: the "lang" cookie / browser language).
#   /register         registration + biometrics (POST /register, /api/face/enroll/*)
#   /dashboard        client: loan application, applications, loans, payments
#   /profile          client: registration data READ-ONLY; phone + e-mail editable (/api/me/*),
#                     anything else -> "Request a change" = a support ticket with topic personal_info
#   /support/my       client: new ticket + "My requests" (accordion with the dialog, close / reopen)
#   /support          guest: a support form for people who cannot log in (POST /api/support/public);
#                     a logged-in client is sent to /support/my
#   /forgot-password  forgot password -> face check -> new password (logic: /api/auth/password-reset/*)
#   /admin            employee: statistics (portfolio analytics + counts)
#   /admin/search     employee: client search + client card (reset biometrics: admin only)
#   /admin/applications  employee: approval queue, checks, approve / reject, issued loans
#   /admin/support    employee: ticket queue (filters by status and topic), dialog, reply, status
# ------------------------------------------------------------
import logging

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse

from app.api.deps import current_client_id, current_employee_id, set_auth_cookie
from app.core import config, security
from app.core.logs import audit, mask_login
from app.core.rate_limit import AUTH_LIMIT, limiter
from app.db import database
from app.services import clients, documents, password_reset, profile
from app.services.auth import check_credentials
from app.services.errors import RuleError
from app.web import i18n
from app.web.templates import templates

router = APIRouter(include_in_schema=False)

# The web form shows its own, more friendly duplicate message.
WEB_MESSAGES = {"duplicate": "A client with this IIN or email already exists."}


def page_text(request, text):
    """An error text of a form in the language of the page (known texts: i18n.API_ERRORS)."""
    return i18n.translate_detail(text, i18n.language_of(request))


def register_form(request, error, enrollment_token, status_code=200, headers=None):
    return templates.TemplateResponse(request, "register.html",
                                      {"error": error, "enrollment_token": enrollment_token,
                                       "enroll_required": config.face.ENROLL_REQUIRED},
                                      status_code=status_code, headers=headers)


@router.get("/")
def home(request: Request):
    if current_employee_id(request):
        return RedirectResponse("/admin", status_code=303)
    if current_client_id(request):
        return RedirectResponse("/dashboard", status_code=303)
    return RedirectResponse("/login", status_code=303)


@router.get("/register")
def register_page(request: Request):
    return register_form(request, None, "")


@router.post("/register")
@limiter.limit(AUTH_LIMIT)
def register(
    request: Request,
    full_name: str = Form(...), iin: str = Form(...), phone: str = Form(...),
    email: str = Form(...), password: str = Form(...), address: str = Form(""),
    birth_date: str = Form(""), marital_status: str = Form("Single"),
    employer_name: str = Form(...), position: str = Form(""), monthly_income: float = Form(...),
    passport_photo: UploadFile = File(None), enrollment_token: str = Form(""),
):
    iin = iin.strip()
    error = None
    reason = None  # short code for the log (we never log the IIN or the e-mail itself)
    # Check 1: IIN must be exactly 12 characters and all of them digits.
    if len(iin) != 12 or not iin.isdigit():
        error, reason = "IIN must contain exactly 12 digits.", "bad_iin"
    # Check 2: income cannot be negative.
    elif monthly_income < 0:
        error, reason = "Monthly income cannot be negative.", "negative_income"

    client_id = None
    if error is None:
        try:
            # One registration fills the tables clients, employment, documents (+ face_references).
            # Check 3 (biometrics) is inside the service, like for /api/auth/register.
            client_id = clients.register_client(iin, full_name, birth_date, phone, address, email,
                                                password, marital_status, enrollment_token=enrollment_token)
        except RuleError as failed:
            error, reason = WEB_MESSAGES.get(failed.reason, failed.detail), failed.reason

    if error is not None:
        audit("register_failed", request, logging.WARNING, via="web", reason=reason)
        # A still valid biometric enrollment is kept, so the user does not have to turn the head again.
        try:
            clients.check_registration_biometrics(enrollment_token)
            kept = enrollment_token
        except RuleError:
            kept = ""
        return register_form(request, page_text(request, error), kept, status_code=400)

    clients.add_employment(client_id, employer_name, position, monthly_income)
    audit("register_ok", request, via="web", client_id=client_id)
    if passport_photo is not None and passport_photo.filename:
        documents.save_document(client_id, "passport", passport_photo)
    return RedirectResponse("/login?registered=1", status_code=303)


@router.get("/login")
def login_page(request: Request):
    registered = request.query_params.get("registered") == "1"
    reset_done = request.query_params.get("reset") == "1"     # after /forgot-password
    return templates.TemplateResponse(request, "login.html",
                                      {"error": None, "registered": registered, "reset_done": reset_done})


@router.post("/login")
@limiter.limit(AUTH_LIMIT)
def login(request: Request, login: str = Form(...), password: str = Form(...)):
    user = check_credentials(login, password)
    if user is not None:
        role, user_id = user
        audit("login_ok", request, role=role, user_id=user_id)
        # The browser gets a signed JWT in an HttpOnly cookie (not a plain id anyone could edit).
        response = RedirectResponse("/admin" if role == "employee" else "/dashboard", status_code=303)
        return set_auth_cookie(response, role, user_id)

    # Failed logins are WARNING: many of them in a row = someone is guessing passwords.
    # The password is NEVER written to the log, the login is masked.
    audit("login_failed", request, logging.WARNING, login=mask_login(login.strip().lower()))
    return templates.TemplateResponse(request, "login.html",
                                      {"error": i18n.text_for(request, "login.wrong"), "registered": False},
                                      status_code=401)


@router.get("/lang/{code}")
def set_language(code: str, request: Request):
    # The language switcher in the header (RU / KZ): remember the choice in a cookie, go back.
    response = RedirectResponse(i18n.safe_next(request.query_params.get("next")), status_code=303)
    if code in i18n.LANGUAGES:
        response.set_cookie(i18n.COOKIE_NAME, code, max_age=365 * 24 * 3600, samesite="lax")
    return response


@router.get("/styleguide")
def styleguide(request: Request):
    # Every shared component live (buttons, statuses, fields, tables...) for the team. No data inside.
    return templates.TemplateResponse(request, "styleguide.html", {
        "statuses": ["Pending", "Overdue", "Paid", "Approved", "Rejected", "Pending Admin Review",
                     "PASS", "FAIL", "MANUAL_REVIEW"],
    })


@router.get("/logout")
def logout(request: Request):
    audit("logout", request)
    response = RedirectResponse("/login", status_code=303)
    response.delete_cookie(security.COOKIE_NAME)
    response.delete_cookie("client_id")
    response.delete_cookie("employee_id")
    return response


@router.get("/dashboard")
def client_dashboard(request: Request):
    client_id = current_client_id(request)
    client = database.get_client(client_id) if client_id else None
    if client is None:
        return RedirectResponse("/login", status_code=303)
    income = database.get_total_income(client_id)
    return templates.TemplateResponse(request, "dashboard.html",
                                      {"client": client, "income": income,
                                       "user_name": client["full_name"], "user_role": "client"})


def current_client(request):
    client_id = current_client_id(request)
    return database.get_client(client_id) if client_id else None


@router.get("/profile")
def client_profile(request: Request):
    client = current_client(request)
    if client is None:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(request, "profile.html",
                                      {"profile": profile.get_profile(client["client_id"]),
                                       "user_name": client["full_name"], "user_role": "client"})


@router.get("/support/my")
def client_support(request: Request):
    client = current_client(request)
    if client is None:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(request, "support_my.html",
                                      {"client": client, "user_name": client["full_name"], "user_role": "client"})


# The employee pages share admin_base.html (side menu). section = the active menu item.
ADMIN_PAGES = {"stats": "admin.html", "search": "admin_search.html",
               "applications": "admin_applications.html", "support": "admin_support.html"}


def employee_page(request, section):
    employee_id = current_employee_id(request)
    employee = database.get_employee(employee_id) if employee_id else None
    if employee is None:
        return RedirectResponse("/login", status_code=303)
    return templates.TemplateResponse(request, ADMIN_PAGES[section],
                                      {"employee": employee, "user_role": "employee", "section": section,
                                       "is_admin": employee["role"] == "admin",
                                       "user_name": employee["full_name"] + " (" + employee["role"] + ")"})


@router.get("/admin")
def admin_dashboard(request: Request):
    return employee_page(request, "stats")


@router.get("/admin/search")
def admin_search_page(request: Request):
    return employee_page(request, "search")


@router.get("/admin/applications")
def admin_applications_page(request: Request):
    return employee_page(request, "applications")


@router.get("/admin/support")
def admin_support_page(request: Request):
    return employee_page(request, "support")


@router.get("/forgot-password")
def forgot_password_page(request: Request):
    return templates.TemplateResponse(request, "forgot_password.html",
                                      {"min_password": password_reset.PASSWORD_MIN_LENGTH})


@router.get("/support")
def support_page(request: Request):
    if current_client_id(request):
        return RedirectResponse("/support/my", status_code=303)
    return templates.TemplateResponse(request, "support.html", {})
