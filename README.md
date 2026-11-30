# TulparCredit: Microfinance IS (manage loan applications and repayments)

| | |
|---|---|
| **Lecture time** | Monday, 16:00–19:00 |
| **Group** | Monday 16:00–19:00 lecture group |
| **Team** | Team 4 (Monday list) |
| **Project** | Microfinance IS: Manage loan applications and repayments. Product name: **TulparCredit** (brand Tulpar) |
| **Course** | INFT3107 Basics of Information Systems, Fall 2026, KBTU |

## Team (student IDs only)

| Student ID | GitHub | My contribution |
|---|---|---|
| 24B031064 | [Fankemp](https://github.com/Fankemp) | Architecture & Security: request/audit logging and rate limits, JWT authentication, split of the app into layers (api / web / services / db / core), frontend base (Tailwind theme, RU/KZ, new login, client and employee pages), `docs/FRONTEND.md` |
| 24B031890 | [dantemustd1e](https://github.com/dantemustd1e) | Data & Database + Face CV + backend. **Database:** 11 of the 25 tables (`support_tickets`, `support_replies`, `password_resets`, `client_changes`, `payment_cards`, `kaspi_qr_sessions`, `payment_transactions`, `face_tokens`, `face_challenges`, `face_enrollments`, `face_references`), their queries in `app/db/` (client search, support, password resets), the upgrade of old database files, seed data and `.env.example`. **Face CV:** open-source OpenCV YuNet + SFace models (OpenCV Zoo) integrated into the backend: biometric registration, liveness by head turns, `face_token` gate, password reset by face. **Backend (Python + FastAPI):** ~30 REST API endpoints and their business logic: support tickets and the admin support queue, client card edit with reason / history / ticket reply, admin search (name / ID / IIN / phone / e-mail), payments (cards with Luhn check, PayPal / Kaspi QR / WeChat Pay demos), password reset, profile, English and Chinese UI (i18n on top of RU/KZ). Also some frontend pages for these features. Part of this work was done on a friend's laptop or sent as a zip, so it may appear in commits not under dantemustd1e |
| 24B031863 | [volor-hue](https://github.com/volor-hue) | App & Dev. Repository owner. First prototype (FastAPI + sqlite3: clients, applications, loans, repayments, approval rules), Telegram bot and staff client search in the bot (`/find`), dark theme, charts, repayment progress bar and empty states (PR #4) |
| 24B031771 | [nurdqulet](https://github.com/nurdqulet) | Systems analysis & requirements: repayment rules (overdue status, late penalty, early payoff) and their block on the client dashboard, ERD of the real database (`mfo-prototype/docs/ERD.md`), error pages 404 / 403 / 500, Kazakh proofreading, mobile fixes |
| 24B031820 | [IssabekovGalymzhan](https://github.com/IssabekovGalymzhan) | Testing: tests, test plan and test report (`mfo-prototype/docs/TEST_PLAN.md`, `TEST_REPORT.md`), portfolio analytics and its empty-database fix, negative API tests, Windows patch |

## What the system does

TulparCredit (brand Tulpar, "winged horse", slogan *Money in a minute*) is a web system for a small microfinance organization
in Kazakhstan. A client registers online and confirms their identity with a **webcam face check**
(face match + liveness by head turns), applies for a loan, gets an automatic or manual decision,
sees the repayment schedule and pays online. Employees work in an admin panel: they approve
applications, search clients, answer support tickets and see portfolio statistics.

Main functions:

1. Registration with face biometrics and login (JWT).
2. Loan application gated by a one-time `face_token` (face match + liveness).
3. Automatic approval (up to 500 000 KZT) or manual approval by an employee.
4. Loans with an annuity repayment schedule, overdue status, late penalty, early payoff.
5. Payments (demo, no real money): bank card with Luhn and brand check, PayPal, Kaspi QR, WeChat Pay; saved default card.
6. Password reset by face (`/forgot-password`), old sessions are revoked.
7. Support tickets: from the client cabinet (`/support/my`) or without login (`/support`); employees answer in `/admin/support`.
8. Read-only client profile (`/profile`): phone and e-mail can be changed by the client, other data only through support.
9. Admin panel: statistics, search, applications, support, client card edit with change history.
10. Interface in 4 languages: Русский, Қазақша, English, 中文.
11. Telegram bot: client notices and `/find` for staff.
12. Audit log, rate limits, roles `admin` / `credit_officer`.

Contacts (demo): tulparcredit@gmail.com, +7 (700) 000-00-00 (demo number).

## How to run

Source root: **`mfo-prototype/`** (this is our `src/` folder, see note below).
Requirements: Python 3.12, pip, a webcam for the face check (optional for browsing). No Docker.

```bash
git clone https://github.com/volor-hue/BIS-Fall-2026-project.git
cd BIS-Fall-2026-project/mfo-prototype
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # Windows: copy .env.example .env
python seed/seed_demo.py                              # demo data (no faces)
python run.py --web-only                              # site: http://127.0.0.1:8001
# python run.py                                       # site + Telegram bot (needs TELEGRAM_BOT_TOKEN in .env)
python -m pytest -q                                   # tests
```

Face models (YuNet + SFace, about 38 MB) download into `models/` on the first start.

Demo accounts (demo only, not real passwords):

| Role | Login | Password |
|---|---|---|
| Admin | `admin` | `admin123` |
| Credit officer | `officer` | `officer123` |
| Client | e-mail from `seed/demo_data.json`, e.g. `nurbek.demo@example.kz` | `demo1234` |

Seed clients have no face data: to try the loan flow, register a new client with the webcam on `/register`.
More: [`mfo-prototype/README_RUN.md`](mfo-prototype/README_RUN.md), [`README_TELEGRAM.md`](mfo-prototype/README_TELEGRAM.md).

## Status of the 4 demo components

| Component | Status | Where |
|---|---|---|
| 5+ functions | ✅ Works (12 functions, see list above) | `mfo-prototype/app/api/`, `app/services/`, `app/face_auth/`, `app/payments/`, `app/repayment_rules/` |
| Multi-language | ✅ Works: RU / KZ / EN / 中文, switch in the header, 578 texts in each language, API errors translated | `app/web/i18n.py`, `app/web/locales/*.json`, `GET /api/i18n` |
| Search | ✅ Works: by full name, client ID, IIN, phone, e-mail (any case, Kazakh/Cyrillic letters); IIN masked in results | `app/db/search.py`, `/admin/search`, `GET /api/search?q=` |
| Admin panel | ✅ Works: 4 pages (statistics, search + client card, applications, support), roles admin / credit_officer | `app/web/pages.py`, `app/web/templates/admin_*.html`, `app/api/admin.py` |

Tests: **462 passed, 2 xfailed** (`python -m pytest -q` on a clean clone of `main` ed1aa5c, 30.11.2026).

## Documents

- Architecture: [`mfo-prototype/docs/ARCHITECTURE.md`](mfo-prototype/docs/ARCHITECTURE.md)
- ER diagram of the real database: [`mfo-prototype/docs/ERD.md`](mfo-prototype/docs/ERD.md)
- Face check: [`mfo-prototype/docs/FACE_AUTH_RU.md`](mfo-prototype/docs/FACE_AUTH_RU.md)
- Frontend: [`mfo-prototype/docs/FRONTEND.md`](mfo-prototype/docs/FRONTEND.md)
- Repayment rules: [`mfo-prototype/docs/REPAYMENT_RULES.md`](mfo-prototype/docs/REPAYMENT_RULES.md)
- Test plan and report: [`TEST_PLAN.md`](mfo-prototype/docs/TEST_PLAN.md), [`TEST_REPORT.md`](mfo-prototype/docs/TEST_REPORT.md)

## Repository structure

```
README.md            this file
mfo-prototype/       source code (our src/)
  app/               FastAPI app: api/, web/, services/, db/, core/, face_auth/, payments/, repayment_rules/
  bot/               Telegram bot
  seed/              demo data (seed_demo.py, demo_data.json)
  tests/             pytest tests
  docs/              technical docs (architecture, ERD, face auth, frontend, repayment rules, test plan and report)
  .env.example       settings template (no secrets)
.gitignore           .env, *.db, models/, uploads/ and logs are never committed
```

No passwords or API keys are stored in the repository: the Telegram token and JWT secret go only into a local `.env`.
