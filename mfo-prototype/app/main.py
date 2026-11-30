# app/main.py
# ------------------------------------------------------------
# The web application (FastAPI). This file only ASSEMBLES the app: logging, rate limits,
# error handlers, the request log, and the routers. The code itself lives in the layers:
#
#   app/api/        REST API routes (JSON), one module per entity; deps.py = who may do what
#   app/web/        HTML pages and templates
#   app/services/   business logic (approval rules, applications, loans, registration)
#   app/db/         the database layer (all SQL)
#   app/core/       settings, security (JWT, passwords), logging, rate limits
#   app/face_auth/  webcam face check (its own router, service and storage)
#   app/payments/   payment methods: cards, PayPal, Kaspi QR, WeChat Pay (demo)
#   app/repayment_rules/  overdue, penalty, early payoff
#   app/web/i18n.py interface languages RU / KK / EN / ZH (API errors translated only on request)
#
# Run it with:   python run.py --web-only    (or: uvicorn app.main:app --reload --port 8001)
# Pages:         http://127.0.0.1:8001
# API docs:      http://127.0.0.1:8001/docs   (Swagger, press "Authorize" to log in)
# ------------------------------------------------------------
import logging
import time

from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api import admin, applications, auth, clients, i18n as i18n_api, loans, password_reset, profile, support
from app.api.deps import who
from app.core import config, rate_limit
from app.core.logs import audit, clean, log, setup_logging
from app.core.rate_limit import limiter
from app.db import database
from app.face_auth.router import router as face_router
from app.payments.router import router as payments_router
from app.repayment_rules.router import router as repayment_rules_router
from app.services.errors import ServiceError
from app.web import i18n, pages
from app.web.templates import templates

# Logs go to the console and to logs/app.log + logs/audit.log (see app/core/logs.py).
setup_logging()
# Settings that were wrong and replaced by defaults are written into the log once (app/core/config.py).
config.log_settings_problems()

app = FastAPI(title="Microfinance IS", description="Loan applications, checks, loans and repayments")

# Rate limiting (see app/core/rate_limit.py): this middleware applies the default limit to every
# endpoint. Endpoints with their own @limiter.limit(...) use only their own limit.
app.state.limiter = limiter
app.add_middleware(SlowAPIMiddleware)

# Create the tables and the default employee when the app starts.
database.init_db()
log.info("app started db=%s", clean(database.DB_FILE))


# ============================================================
# Errors
# ============================================================

TOO_MANY_REQUESTS = "Too many requests. Please wait a minute and try again."


def translated(request, detail):
    # API errors stay in English for programs; translated only if the caller chose a language
    # (?lang=, the site's "lang" cookie, Accept-Language). See app/web/i18n.py.
    return i18n.translate_detail(detail, i18n.api_language(request))


def rate_limit_exceeded(request: Request, exc: RateLimitExceeded):
    # Called when an IP went over a limit: answer 429 Too Many Requests.
    ip = request.client.host if request.client else "-"
    if rate_limit.should_audit(ip, exc.detail):
        audit("rate_limited", request, logging.WARNING, method=request.method,
              path=request.url.path, limit=exc.detail)
    # Retry-After tells the client how many seconds to wait (the length of the limit window).
    headers = {"Retry-After": str(exc.limit.limit.get_expiry())}
    # The login and registration FORMS show the error on the same page in the user's language,
    # the API answers JSON in English.
    page_text = i18n.text_for(request, "errors.too_many_requests")
    if request.url.path == "/login":
        return templates.TemplateResponse(request, "login.html",
                                          {"error": page_text, "registered": False},
                                          status_code=429, headers=headers)
    if request.url.path == "/register":
        return pages.register_form(request, page_text, "", status_code=429, headers=headers)
    return JSONResponse({"detail": translated(request, TOO_MANY_REQUESTS)}, status_code=429, headers=headers)


def service_error(request: Request, exc: ServiceError):
    # A business rule said no (app/services/errors.py): same JSON shape as FastAPI's own errors.
    return JSONResponse({"detail": translated(request, exc.detail)}, status_code=exc.status_code)


# Error pages (templates/error.html): only for a person in a browser who opened a PAGE.
# Programs (/api/*, /docs, Swagger, files in /static) keep the JSON / plain answer.
NOT_PAGES = ("/api/", "/static/", "/docs", "/redoc", "/openapi.json")
ERROR_PAGES = {404: "404", 403: "403", 500: "500"}  # any other code -> the general "other" texts


def wants_error_page(request: Request):
    path = request.url.path
    if path.startswith(NOT_PAGES):
        return False
    return "text/html" in request.headers.get("accept", "")


def error_page(request: Request, status_code, headers=None):
    kind = ERROR_PAGES.get(status_code, "other")
    return templates.TemplateResponse(request, "error.html", {"code": status_code, "kind": kind},
                                      status_code=status_code, headers=headers)


async def http_error(request: Request, exc: StarletteHTTPException):
    # Every HTTPException (401/403/404/400...): FastAPI's normal answer (headers kept), text translated on request.
    if wants_error_page(request):
        return error_page(request, exc.status_code, headers=exc.headers)
    detail = translated(request, exc.detail)
    if detail is not exc.detail:
        exc = StarletteHTTPException(exc.status_code, detail, headers=exc.headers)
    return await http_exception_handler(request, exc)


def server_error(request: Request, exc: Exception):
    # The code crashed (the traceback is already in logs/app.log, see log_requests below):
    # a browser gets the 500 page, a program gets JSON. The error itself is never shown to the user.
    if wants_error_page(request):
        return error_page(request, 500)
    return JSONResponse({"detail": translated(request, "Internal Server Error")}, status_code=500)


app.add_exception_handler(RateLimitExceeded, rate_limit_exceeded)
app.add_exception_handler(ServiceError, service_error)
app.add_exception_handler(StarletteHTTPException, http_error)
app.add_exception_handler(Exception, server_error)


# ============================================================
# Request log: this function runs around EVERY request (pages and API).
# It writes one line per request into logs/app.log, and the full traceback if the code crashed.
# It is added AFTER the rate limit middleware, so it runs first and also logs blocked (429) requests.
# ============================================================

@app.middleware("http")
async def log_requests(request: Request, call_next):
    request.state.user = who(request)  # audit() in app/core/logs.py reads it
    ip = request.client.host if request.client else "-"
    start = time.perf_counter()
    try:
        response = await call_next(request)
    except Exception:
        # log.exception also saves the traceback, so the error can be found later.
        log.exception("request crashed method=%s path=%s ip=%s user=%s",
                      request.method, clean(request.url.path), ip, request.state.user)
        raise
    ms = (time.perf_counter() - start) * 1000
    # 4xx/5xx (wrong data, wrong password, not found, server error) are logged as WARNING.
    level = logging.WARNING if response.status_code >= 400 else logging.INFO
    log.log(level, "request method=%s path=%s status=%s ms=%.0f ip=%s user=%s",
            request.method, clean(request.url.path), response.status_code, ms, ip, request.state.user)
    return response


# ============================================================
# Routers. REST API (JSON) is protected with JWT:
#   public:    POST /api/auth/register, POST /api/auth/login, POST /api/clients (registration)
#   employee:  everything
#   client:    only their own data (another client's data -> 403)
#   no token:  401
# ============================================================

def add_routes(router):
    # Why not app.include_router(router)? Since FastAPI 0.16x an included router stays ONE object
    # inside app.routes, and slowapi's middleware only looks at the top-level routes. It would not
    # find these endpoints and the DEFAULT rate limit (MFO_RATE_LIMIT_DEFAULT) would silently not
    # apply to them. The routes of an APIRouter already carry their full path, tags and
    # dependencies, so adding them one by one keeps every endpoint visible to the limiter.
    # (tests/test_rate_limit.py checks that the default limit works.)
    app.router.routes.extend(router.routes)


add_routes(auth.router)            # /api/auth/*
add_routes(clients.router)         # /api/clients/*, /api/employees
add_routes(applications.router)    # /api/applications/*
add_routes(loans.router)           # /api/loans/*, /api/repayments/{id}/pay
add_routes(face_router)            # /api/face/*, /face        (app/face_auth/router.py)
add_routes(payments_router)        # /api/payment-methods/*, Kaspi QR (app/payments/router.py)
add_routes(repayment_rules_router)  # /api/loans/{id}/early-payoff (app/repayment_rules/router.py)
add_routes(password_reset.router)  # /api/auth/password-reset/* (forgot password by face)
add_routes(support.router)         # /api/support/* (tickets to the employees)
add_routes(profile.router)         # /api/me/profile, /api/me/contacts (the client's own profile)
add_routes(admin.router)           # /api/search, /api/analytics/portfolio, reset biometrics (admin)
add_routes(i18n_api.router)        # /api/i18n (interface texts RU / KK / EN / ZH for the frontend)
add_routes(pages.router)           # HTML pages

# CSS, JS of the pages (app/web/static/; app.css is built by python -m app.web.build_css).
app.mount("/static", StaticFiles(directory=config.STATIC_DIR), name="static")
