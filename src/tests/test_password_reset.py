# tests/test_password_reset.py
# "Forgot password" by face (app/api/password_reset.py, app/services/password_reset.py):
#   start (generic answer) -> verify (face) -> liveness (head turns) -> one-time reset token -> complete.
# Fake computer-vision engine (tests/face_fakes.py): no real photos, no OpenCV models.
import io
import logging

import pytest

from face_fakes import image
from test_face import CLIENT, GOOD_LEFT, GOOD_RIGHT, enroll

START = "/api/auth/password-reset/start"
VERIFY = "/api/auth/password-reset/verify"
LIVENESS = "/api/auth/password-reset/liveness"
COMPLETE = "/api/auth/password-reset/complete"
NEW_PASSWORD = "brand-new-pass-77"


@pytest.fixture
def person(client, fake_engine):
    token = enroll(client).json()["enrollment_token"]
    r = client.post("/api/auth/register", json=dict(CLIENT, enrollment_token=token))
    assert r.status_code == 201
    return r.json()["user_id"]


def verify(client, reset_id, tag="me"):
    return client.post(VERIFY, data={"reset_id": reset_id},
                       files={"file": ("snapshot.jpg", io.BytesIO(image(tag)), "image/jpeg")})


def turns(client, reset_id, challenge_id):
    files = [("frames_right", (f"r{i}.jpg", image(t), "image/jpeg")) for i, t in enumerate(GOOD_RIGHT)]
    files += [("frames_left", (f"l{i}.jpg", image(t), "image/jpeg")) for i, t in enumerate(GOOD_LEFT)]
    return client.post(LIVENESS, data={"reset_id": reset_id, "challenge_id": challenge_id}, files=files)


def reset_token(client, identifier=CLIENT["email"]):
    reset_id = client.post(START, json={"identifier": identifier}).json()["reset_id"]
    first = verify(client, reset_id).json()
    assert first["match"] is True and first["liveness_required"] is True
    live = turns(client, reset_id, first["challenge_id"]).json()
    assert live["passed"] is True
    return live["reset_token"]


def login(client, password):
    return client.post("/api/auth/login", data={"username": CLIENT["email"], "password": password})


def test_start_answers_the_same_for_known_and_unknown_accounts(client, person):
    known = client.post(START, json={"identifier": CLIENT["email"]})
    unknown = client.post(START, json={"identifier": "nobody@nowhere.kz"})
    assert known.status_code == unknown.status_code == 200
    a, b = known.json(), unknown.json()
    assert set(a) == set(b) and a["detail"] == b["detail"]
    assert a["reset_id"] != b["reset_id"]


def test_unknown_account_gets_the_no_biometrics_answer_without_face_compare(client, person, fake_engine):
    reset_id = client.post(START, json={"identifier": "nobody@nowhere.kz"}).json()["reset_id"]
    fake_engine.clear()
    r = verify(client, reset_id)
    assert r.status_code == 200
    assert r.json() == {"match": False, "no_biometrics": True, "reason": r.json()["reason"],
                        "reason_code": "no_biometrics", "reason_params": {}}     # + code for the 4 languages
    assert "поддержку" in r.json()["reason"]
    assert fake_engine == []           # nothing to compare with


def test_account_without_biometrics_gets_the_same_answer(client):
    plain = dict(CLIENT, iin="900101300999", email="plain@test.kz", phone="+77010000099")
    assert client.post("/api/auth/register", json=plain).status_code == 201
    reset_id = client.post(START, json={"identifier": "plain@test.kz"}).json()["reset_id"]
    assert verify(client, reset_id).json()["no_biometrics"] is True


def test_full_flow_changes_password_and_ends_old_sessions(client, person, as_user):
    old_session = as_user(CLIENT["email"], CLIENT["password"])
    assert old_session.get("/api/auth/me").status_code == 200

    token = reset_token(client, identifier=CLIENT["phone"])          # by phone this time
    r = client.post(COMPLETE, json={"reset_token": token, "new_password": NEW_PASSWORD,
                                    "new_password_confirm": NEW_PASSWORD})
    assert r.status_code == 200 and r.json()["ok"] is True

    # the old token (issued before the change) no longer works
    me = old_session.get("/api/auth/me")
    assert me.status_code == 401 and "password change" in me.json()["detail"]
    # the old password is gone, the new one works
    assert login(client, CLIENT["password"]).status_code == 401
    assert login(client, NEW_PASSWORD).status_code == 200


def test_identifier_by_iin_works(client, person):
    assert reset_token(client, identifier=CLIENT["iin"])


def test_reset_token_is_single_use(client, person):
    token = reset_token(client)
    body = {"reset_token": token, "new_password": NEW_PASSWORD, "new_password_confirm": NEW_PASSWORD}
    assert client.post(COMPLETE, json=body).status_code == 200
    again = client.post(COMPLETE, json=dict(body, new_password="x" * 8, new_password_confirm="x" * 8))
    assert again.status_code == 403


def test_bad_new_password_does_not_burn_the_token(client, person):
    token = reset_token(client)
    mismatch = client.post(COMPLETE, json={"reset_token": token, "new_password": "abcd1234",
                                           "new_password_confirm": "abcd12345"})
    assert mismatch.status_code == 400
    short = client.post(COMPLETE, json={"reset_token": token, "new_password": "ab", "new_password_confirm": "ab"})
    assert short.status_code == 400
    ok = client.post(COMPLETE, json={"reset_token": token, "new_password": NEW_PASSWORD,
                                     "new_password_confirm": NEW_PASSWORD})
    assert ok.status_code == 200


def test_made_up_token_is_refused(client, person):
    r = client.post(COMPLETE, json={"reset_token": "made-up-token-123", "new_password": NEW_PASSWORD,
                                    "new_password_confirm": NEW_PASSWORD})
    assert r.status_code == 403


def test_other_face_does_not_get_a_token(client, person):
    reset_id = client.post(START, json={"identifier": CLIENT["email"]}).json()["reset_id"]
    r = verify(client, reset_id, "other").json()
    assert r["match"] is False and "reset_token" not in r and "challenge_id" not in r


def test_face_attempts_are_limited(client, person):
    reset_id = client.post(START, json={"identifier": CLIENT["email"]}).json()["reset_id"]
    from app.services import password_reset
    for _ in range(password_reset.MAX_FACE_ATTEMPTS):
        assert verify(client, reset_id, "other").status_code == 200
    assert verify(client, reset_id, "me").status_code == 429


def test_challenge_of_another_reset_cannot_be_used(client, person):
    reset_id = client.post(START, json={"identifier": CLIENT["email"]}).json()["reset_id"]
    first = verify(client, reset_id).json()
    stranger = client.post(START, json={"identifier": "nobody@nowhere.kz"}).json()["reset_id"]
    assert turns(client, stranger, first["challenge_id"]).status_code == 403


def test_start_is_rate_limited(client):
    codes = [client.post(START, json={"identifier": f"user{i}@test.kz"}).status_code for i in range(7)]
    assert codes[:5] == [200] * 5 and 429 in codes


def test_audit_log_has_the_events_but_never_the_password_or_token(client, person, caplog):
    caplog.set_level(logging.INFO)
    token = reset_token(client)
    client.post(COMPLETE, json={"reset_token": token, "new_password": NEW_PASSWORD,
                                "new_password_confirm": NEW_PASSWORD})
    text = caplog.text
    assert "password_reset_started" in text and "password_reset_done" in text
    assert NEW_PASSWORD not in text and token not in text and CLIENT["email"] not in text


def test_web_pages_link_to_forgot_password(client):
    assert 'href="/forgot-password"' in client.get("/login").text
    page = client.get("/forgot-password")
    assert page.status_code == 200 and 'id="fp-start"' in page.text and "password-reset/verify" in page.text
    assert "Пароль изменён" in client.get("/login?reset=1").text
