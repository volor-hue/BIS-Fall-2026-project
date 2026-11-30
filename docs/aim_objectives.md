# Aim and objectives

## Problem and users

Small microfinance organizations (MFOs) in Kazakhstan still check identity by photos of documents or
office visits, review applications by hand and keep repayments in spreadsheets. Clients lose time,
and the MFO risks fraud (someone applies with another person's documents or photo).
**Users:** clients who need a small loan, credit officers who review applications, and the MFO administrator.

## Aim

To build a web information system that lets a client get a microloan fully online, with identity
confirmed by a webcam face check, and lets employees manage applications, repayments and support
in one admin panel.

## Objectives (each can be checked)

1. **Online identity check.** A loan application is accepted only with a valid one-time `face_token`
   issued after a face match and a liveness check (random head turns).
   *Check:* `POST /api/applications` without a token returns 403; `tests/test_face*.py`.
2. **Full loan cycle.** Application → automatic decision (up to 500 000 KZT) or manual approval →
   loan with annuity schedule → payment (card / PayPal / Kaspi QR / WeChat Pay, demo) → early payoff and late penalty.
   *Check:* `tests/test_approval.py`, `test_payments.py`, `test_repayment_rules.py`, `test_wechat_pay.py`.
3. **Admin panel with search.** Employees find a client by name, ID, IIN, phone or e-mail in under one second
   and see statistics, applications and support tickets on separate pages.
   *Check:* `/admin`, `/admin/search`, `/admin/applications`, `/admin/support`; `tests/test_admin_search.py`.
4. **Four interface languages.** Every page and API error is available in RU, KZ, EN and 中文 with the same set of keys.
   *Check:* `tests/test_i18n.py` (all 4 locale files have the same keys and placeholders).
5. **Security and support.** JWT login, roles admin / credit_officer, rate limits, audit log, password reset by face,
   and support tickets that clients can open even without logging in.
   *Check:* `tests/test_jwt.py`, `test_access.py`, `test_rate_limit.py`, `test_password_reset.py`, `test_support.py`.
