# app/services/password_reset.py
# ------------------------------------------------------------
# "Forgot password?" WITHOUT e-mail or SMS: the client proves who they are with the SAME face check
# as before a loan (match with the enrolled biometrics + random head turns = liveness).
#
#   1. start(identifier)        e-mail / phone / IIN -> reset_id. The answer is the SAME whether the
#                               account exists or not (nobody can test which e-mails are registered).
#   2. face step (app/api/password_reset.py): snapshot + head turns, at most MAX_FACE_ATTEMPTS per reset_id
#   3. issue_token(reset_id)    face passed -> one-time reset_token, valid TOKEN_MINUTES
#   4. complete(token, pw, pw2) new password (same rule as registration) -> clients.password_changed_at
#                               = now, so every login token issued before it is refused (app/api/deps.py).
#
# Limits: MFO_RATE_LIMIT_AUTH per IP on start/complete, SUBMIT on the face steps (app/core/rate_limit.py),
# MAX_FACE_ATTEMPTS per reset, MAX_RESETS_PER_HOUR per client. All steps are written to audit.log.
# ------------------------------------------------------------
import secrets
import time

from app.db import database, password_resets
from app.services.errors import RuleError, ServiceError

RESET_MINUTES = 10            # time to pass the face check after "Continue"
TOKEN_MINUTES = 10            # time to type the new password after the face check
MAX_FACE_ATTEMPTS = 3
MAX_RESETS_PER_HOUR = 5
PASSWORD_MIN_LENGTH = 4       # the same as registration (ClientIn.password, register.html minlength)
PASSWORD_MAX_LENGTH = 128

RESET_BAD = "The password recovery is unknown, expired or already used. Start again."
TOO_MANY_ATTEMPTS = "Too many attempts. Start the password recovery again."
PASSWORD_SHORT = f"The password must be at least {PASSWORD_MIN_LENGTH} characters long"
PASSWORD_MISMATCH = "The passwords do not match"


class ResetDenied(ServiceError):
    """Unknown / expired / used reset -> 403."""
    status_code = 403


class TooManyAttempts(ServiceError):
    status_code = 429


def start(identifier):
    """Returns (reset_id, client_id or None). The caller answers the same way in both cases."""
    client_id = database.find_client_id(identifier)
    if client_id is not None and password_resets.recent_count(client_id, 60) >= MAX_RESETS_PER_HOUR:
        # Too many resets of this account in an hour: continue "blind" (the face step will not match),
        # so the answer still looks the same and the limit cannot be used to find accounts.
        client_id = None
    reset_id = secrets.token_urlsafe(24)
    password_resets.create(reset_id, client_id, RESET_MINUTES)
    return reset_id, client_id


def take_face_attempt(reset_id):
    """Count one face attempt -> client_id (None = no such account). Raises ResetDenied / TooManyAttempts."""
    attempt = password_resets.take_attempt(reset_id, MAX_FACE_ATTEMPTS)
    if attempt is None:
        raise ResetDenied(RESET_BAD, reason="bad_reset")
    if attempt.get("too_many"):
        raise TooManyAttempts(TOO_MANY_ATTEMPTS, reason="too_many")
    return attempt["client_id"]


def client_of(reset_id):
    """client_id of a started (not yet verified) reset for the head-turn step. Raises ResetDenied."""
    client_id = password_resets.started_client(reset_id)
    if client_id is None:
        raise ResetDenied(RESET_BAD, reason="bad_reset")
    return client_id


def issue_token(reset_id):
    """The face check passed -> a one-time reset_token (only its hash is stored)."""
    token = secrets.token_urlsafe(32)
    if not password_resets.mark_verified(reset_id, token, TOKEN_MINUTES):
        raise ResetDenied(RESET_BAD, reason="bad_reset")
    return token


def check_new_password(password, confirm):
    password = password or ""
    if len(password) < PASSWORD_MIN_LENGTH or len(password) > PASSWORD_MAX_LENGTH:
        raise RuleError(PASSWORD_SHORT, reason="weak_password")
    if password != (confirm or ""):
        raise RuleError(PASSWORD_MISMATCH, reason="mismatch")


def complete(token, password, confirm):
    """Set the new password with a one-time reset_token. Returns client_id."""
    check_new_password(password, confirm)   # checked BEFORE the token is used up (a typo does not burn it)
    client_id = password_resets.use_token(token)
    if client_id is None:
        raise ResetDenied(RESET_BAD, reason="bad_token")
    database.set_client_password(client_id, password, time.time())
    return client_id
