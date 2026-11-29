# tests/test_wechat_pay.py
# WeChat Pay (demo) for one repayment: the same rules as Kaspi QR (app/payments/):
# a one-time QR for THIS payment and THIS client, expires in 10 minutes, recorded as paid_with=wechat_pay.
import logging

from app.payments import storage
from test_payments import CAROL, DAN, carol  # noqa: F401  (carol is a pytest fixture)


def test_wechat_qr_pays_one_payment_once(carol, caplog):  # noqa: F811
    caplog.set_level(logging.INFO)
    pid = carol.payments[0]
    assert carol.post(f"/api/repayments/{pid}/pay", json={"method": "wechat_pay", "qr_ref": "fake"}).status_code == 400
    qr = carol.post(f"/api/repayments/{pid}/wechat-qr").json()
    assert qr["svg"].startswith("<svg") and qr["qr_text"].startswith("weixin://wxpay/bizpayurl?pr=MFODEMO")
    assert f"payment={pid}" in qr["qr_text"] and qr["expires_in"] == 600
    # a QR of one repayment cannot pay another one
    other = carol.post(f"/api/repayments/{carol.payments[1]}/pay", json={"method": "wechat_pay", "qr_ref": qr["qr_ref"]})
    assert other.status_code == 400
    r = carol.post(f"/api/repayments/{pid}/pay", json={"method": "wechat_pay", "qr_ref": qr["qr_ref"]})
    assert r.status_code == 200 and r.json()["paid_method"] == "WeChat Pay"
    rows = carol.get(f"/api/loans/{carol.loan_id}/repayments").json()
    assert rows[0]["paid_method"] == "WeChat Pay"
    assert "paid_with=wechat_pay" in caplog.text and "method=wechat" not in caplog.text.replace("request method=", "")
    # used once: a second payment with the same QR, or a QR for a paid payment, is refused
    assert carol.post(f"/api/repayments/{pid}/wechat-qr").status_code == 400
    assert carol.post(f"/api/repayments/{pid}/pay", json={"method": "wechat_pay", "qr_ref": qr["qr_ref"]}).status_code == 400


def test_kaspi_and_wechat_references_are_not_interchangeable(carol):  # noqa: F811
    pid = carol.payments[0]
    kaspi = carol.post(f"/api/repayments/{pid}/kaspi-qr").json()["qr_ref"]
    wechat = carol.post(f"/api/repayments/{pid}/wechat-qr").json()["qr_ref"]
    assert carol.post(f"/api/repayments/{pid}/pay", json={"method": "wechat_pay", "qr_ref": kaspi}).status_code == 400
    assert carol.post(f"/api/repayments/{pid}/pay", json={"method": "kaspi_qr", "qr_ref": wechat}).status_code == 400
    assert carol.post(f"/api/repayments/{pid}/pay", json={"method": "wechat_pay", "qr_ref": wechat}).status_code == 200


def test_expired_wechat_qr_is_refused(carol):  # noqa: F811
    pid = carol.payments[0]
    ref = storage.create_qr_session(pid, carol.get("/api/auth/me").json()["user_id"], 1000.0, -1, provider="wechat")
    assert carol.post(f"/api/repayments/{pid}/pay", json={"method": "wechat_pay", "qr_ref": ref}).status_code == 400


def test_only_the_owner_gets_a_wechat_qr(carol, client, as_user, staff):  # noqa: F811
    assert client.post("/api/auth/register", json=DAN).status_code == 201
    dan = as_user(DAN["email"], DAN["password"])
    pid = carol.payments[0]
    assert dan.post(f"/api/repayments/{pid}/wechat-qr").status_code == 403
    assert staff.post(f"/api/repayments/{pid}/wechat-qr").status_code == 403
    assert client.post(f"/api/repayments/{pid}/wechat-qr").status_code == 401


def test_early_payoff_refuses_wechat(carol):  # noqa: F811
    r = carol.post(f"/api/loans/{carol.loan_id}/early-payoff", json={"method": "wechat_pay", "qr_ref": "x"})
    assert r.status_code == 400 and "QR" in r.json()["detail"]


def test_dashboard_has_wechat_tab_and_green_logo(carol):  # noqa: F811
    page = carol.get("/dashboard").text
    assert 'data-method="wechat_pay"' in page and "WeChat Pay" in page
    assert "#07C160" in page and "wechat-qr" in page


def test_wechat_qr_decodes(carol):  # noqa: F811
    try:
        import cv2
        import numpy as np
    except ImportError:
        return
    from app.payments import qr as qr_module
    text = carol.post(f"/api/repayments/{carol.payments[0]}/wechat-qr").json()["qr_text"]
    m = qr_module.matrix(text)
    img = np.full((len(m) + 8, len(m) + 8), 255, np.uint8)
    for y, row in enumerate(m):
        for x, dark in enumerate(row):
            if dark:
                img[y + 4, x + 4] = 0
    img = cv2.resize(img, None, fx=8, fy=8, interpolation=cv2.INTER_NEAREST)
    assert cv2.QRCodeDetector().detectAndDecode(img)[0] == text
