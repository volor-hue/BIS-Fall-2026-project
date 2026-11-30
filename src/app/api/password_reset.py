# app/api/password_reset.py
# ------------------------------------------------------------
# "Forgot password?" by face (public: the person cannot log in). Page: /forgot-password.
#   POST /api/auth/password-reset/start      {"identifier": e-mail | phone | IIN} -> reset_id (same answer for
#                                            unknown accounts: nobody can test which e-mails are registered)
#   POST /api/auth/password-reset/verify     form: reset_id + "look straight" snapshot (file or image_base64)
#                                            -> match: a head-turn challenge {challenge_id, steps}
#                                            -> no biometrics for these details: {"no_biometrics": true} (contact support)
#   POST /api/auth/password-reset/liveness   form: reset_id + challenge_id + frames_right/frames_left
#                                            -> passed: one-time reset_token (10 min)
#   POST /api/auth/password-reset/complete   {"reset_token", "new_password", "new_password_confirm"}
#                                            -> the password is changed, all old login tokens stop working
# The face check itself is the existing one (app/face_auth/: YuNet + SFace + head-turn liveness).
# Rules and limits: app/services/password_reset.py.
# ------------------------------------------------------------
import base64
import logging
from typing import List, Optional

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field

from app.core.config import face as face_config
from app.core.logs import audit, log
from app.core.rate_limit import AUTH_LIMIT, SUBMIT_LIMIT, limiter
from app.face_auth import liveness, reasons, service as face_service, storage as face_storage
from app.face_auth.router import check_image, read_frames
from app.services import password_reset

router = APIRouter(prefix="/api/auth/password-reset", tags=["password reset"])

GENERIC_STARTED = "If such an account exists, confirm your identity with your face."
NO_BIOMETRICS = ("Подтвердить личность по лицу не получится: для этих данных нет биометрии. "
                 "Обратитесь в поддержку — сотрудник поможет восстановить доступ.")


class ResetStartIn(BaseModel):
    identifier: str = Field(min_length=3, max_length=120, examples=["client@test.kz"])


class ResetCompleteIn(BaseModel):
    reset_token: str = Field(min_length=10, max_length=200)
    new_password: str = Field(max_length=128)
    new_password_confirm: str = Field(max_length=128)


def run_cv(function, *args):
    try:
        return function(*args)
    except (ImportError, OSError):
        log.exception("face check unavailable")
        raise HTTPException(503, "Face check is not available on the server right now. Try again later.")


def _issue(request, reset_id, client_id):
    token = password_reset.issue_token(reset_id)
    audit("password_reset_face_ok", request, client_id=client_id)
    return {"reset_token": token, "reset_token_expires_in": password_reset.TOKEN_MINUTES * 60}


@router.post("/start")
@limiter.limit(AUTH_LIMIT)
def api_reset_start(body: ResetStartIn, request: Request):
    reset_id, client_id = password_reset.start(body.identifier)
    # The log says whether an account was found (employees may need it); the ANSWER never does.
    audit("password_reset_started", request, client_id=client_id or "-", found=client_id is not None)
    return {"reset_id": reset_id, "detail": GENERIC_STARTED,
            "expires_in": password_reset.RESET_MINUTES * 60, "max_attempts": password_reset.MAX_FACE_ATTEMPTS}


@router.post("/verify")
@limiter.limit(SUBMIT_LIMIT)
def api_reset_verify(request: Request, reset_id: str = Form(..., max_length=100),
                     file: Optional[UploadFile] = File(None), image_base64: Optional[str] = Form(None)):
    if file is not None:
        live = file.file.read(face_config.MAX_SNAPSHOT_BYTES + 1)
    elif image_base64:
        try:
            live = base64.b64decode(image_base64.split(",")[-1], validate=True)
        except ValueError:
            raise HTTPException(400, "image_base64 is not valid base64")
    else:
        raise HTTPException(400, "Send a webcam snapshot as 'file' or 'image_base64'")
    check_image(live, face_config.MAX_SNAPSHOT_BYTES)
    try:
        client_id = password_reset.take_face_attempt(reset_id)
    except password_reset.ServiceError as error:
        audit("password_reset_face", request, logging.WARNING, passed=False, reason=error.reason)
        raise
    references = face_storage.get_references(client_id) if client_id else []
    if not references:
        # Unknown account and an account without biometrics get the SAME answer.
        audit("password_reset_face", request, logging.WARNING, client_id=client_id or "-", passed=False,
              reason="no_biometrics")
        return reasons.annotate({"match": False, "no_biometrics": True, "reason": NO_BIOMETRICS})

    result = run_cv(face_service.start_check, face_service.references_from_db(references), live)
    anchor = result.pop("anchor", None)
    audit("password_reset_face", request, logging.INFO if result["match"] else logging.WARNING,
          client_id=client_id, match=result["match"], score=result["score"])
    reasons.annotate(result)
    if not result["match"]:
        return result
    if not face_config.LIVENESS_ENABLED:
        result["liveness_required"] = False
        result.update(_issue(request, reset_id, client_id))
        return result
    steps = liveness.new_steps()
    result.update(liveness_required=True, steps=steps,
                  challenge_id=face_storage.create_challenge(client_id, steps, anchor, face_config.CHALLENGE_SECONDS),
                  challenge_expires_in=face_config.CHALLENGE_SECONDS)
    return result


@router.post("/liveness")
@limiter.limit(SUBMIT_LIMIT)
def api_reset_liveness(request: Request, reset_id: str = Form(..., max_length=100),
                       challenge_id: str = Form(..., max_length=100),
                       frames_right: List[UploadFile] = File(None), frames_left: List[UploadFile] = File(None)):
    frames = {"right": read_frames(frames_right, face_config.MAX_FRAMES),
              "left": read_frames(frames_left, face_config.MAX_FRAMES)}
    client_id = password_reset.client_of(reset_id)
    challenge = face_storage.consume_challenge(challenge_id, client_id)
    if challenge is None:
        audit("password_reset_liveness", request, logging.WARNING, client_id=client_id, passed=False,
              reason="bad_challenge")
        raise HTTPException(403, "The head-turn check is unknown, expired or already used. Start again.")
    references = face_service.references_from_db(face_storage.get_references(client_id))
    result = run_cv(face_service.finish_check, challenge, references, frames)
    audit("password_reset_liveness", request, logging.INFO if result["passed"] else logging.WARNING,
          client_id=client_id, passed=result["passed"])
    reasons.annotate(result)
    if result["passed"]:
        result.update(_issue(request, reset_id, client_id))
    return result


@router.post("/complete")
@limiter.limit(AUTH_LIMIT)
def api_reset_complete(body: ResetCompleteIn, request: Request):
    try:
        client_id = password_reset.complete(body.reset_token, body.new_password, body.new_password_confirm)
    except password_reset.ServiceError as error:
        audit("password_reset_failed", request, logging.WARNING, reason=error.reason)
        raise
    # The password itself is never logged.
    audit("password_reset_done", request, logging.WARNING, client_id=client_id, sessions="revoked")
    return {"ok": True, "detail": "Password changed. Log in with your new password."}
