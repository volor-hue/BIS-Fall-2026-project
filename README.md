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
| 24B031890 | [dantemustd1e](https://github.com/dantemustd1e) | Application & Development. **Backend (Python + FastAPI):** ~30 REST API endpoints and their business logic: support tickets and the admin support queue, client card edit with reason / masked history / ticket reply, admin search (name / ID / IIN / phone / e-mail) and admin-only actions, payments (saved cards with Luhn check, PayPal / Kaspi QR / WeChat Pay demos), password reset by face, client profile, English and Chinese UI (i18n on top of RU/KZ), seed data and `.env.example`. **Face CV:** open-source OpenCV YuNet + SFace models (OpenCV Zoo) integrated into the backend: biometric registration, liveness by head turns, `face_token` gate for loan applications. **Frontend:** Tulpar theme, all pages on the Tulpar layout in 4 languages, `/profile`, `/support/my`, the 4 admin pages, payment window and camera hints |
| 24B031863 | [volor-hue](https://github.com/volor-hue) | Data & Database. Repository owner. First prototype (FastAPI + sqlite3: clients, applications, loans, repayments, approval rules), Telegram bot and staff client search in the bot (`/find`), `run.py` launcher with one shared database path, live deploy on his VPS (systemd, nginx, HTTPS), dark theme, charts, repayment progress bar and empty states (PR #4) |
| 24B031771 | [nurdqulet](https://github.com/nurdqulet) | Systems analysis & requirements: repayment rules (overdue status, late penalty, early payoff) and their block on the client dashboard, ERD of the real database (`src/docs/ERD.md`), error pages 404 / 403 / 500, Kazakh proofreading, mobile fixes |
| 24B031820 | [IssabekovGalymzhan](https://github.com/IssabekovGalymzhan) | Testing, analytics and integration: test plan and test report (`src/docs/TEST_PLAN.md`, `TEST_REPORT.md`), boundary tests (500 000 KZT, 40% of income, age 18), negative API tests, site / Telegram bot consistency tests, portfolio analytics and its empty-database fix, Windows patch |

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

**Live demo:** [https://162-35-43-103.sslip.io](https://162-35-43-103.sslip.io) (opens the login page). The web app and the Telegram bot are deployed on the team's Ubuntu VPS behind nginx with HTTPS.

Source root: **`src/`** (the code).
Requirements: Python 3.12, pip, a webcam for the face check (optional for browsing). No Docker.

```bash
git clone https://github.com/volor-hue/BIS-Fall-2026-project.git
cd BIS-Fall-2026-project/src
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
| Admin | `admin` | `admin123` (demo only) |
| Credit officer | `officer` | `officer123` (demo only) |
| Client | e-mail from `seed/demo_data.json`, e.g. `nurbek.demo@example.kz` | `demo1234` (demo only) |

Seed clients have no face data: to try the loan flow, register a new client with the webcam on `/register`.
More: [`src/README_RUN.md`](src/README_RUN.md), [`README_TELEGRAM.md`](src/README_TELEGRAM.md).

## Status of the 4 demo components

| Component | Status | Where |
|---|---|---|
| 5+ functions | ✅ Works (12 functions, see list above) | `src/app/api/`, `app/services/`, `app/face_auth/`, `app/payments/`, `app/repayment_rules/` |
| Multi-language | ✅ Works: RU / KZ / EN / 中文, switch in the header, 578 texts in each language, API errors translated | `app/web/i18n.py`, `app/web/locales/*.json`, `GET /api/i18n` |
| Search | ✅ Works: by full name, client ID, IIN, phone, e-mail (any case, Kazakh/Cyrillic letters); IIN masked in results | `app/db/search.py`, `/admin/search`, `GET /api/search?q=` |
| Admin panel | ✅ Works: 4 pages (statistics, search + client card, applications, support), roles admin / credit_officer | `app/web/pages.py`, `app/web/templates/admin_*.html`, `app/api/admin.py` |

Tests: **462 passed, 2 xfailed** (`python -m pytest -q` on a clean clone of `main` 27a95c9 (after the rename to `src/`), 30.11.2026).

## Documents

End-term project documents (folder [`docs/`](docs/)):

- Aim and objectives: [`docs/aim_objectives.md`](docs/aim_objectives.md)
- Competitor analysis and SWOT: [`docs/competitors_swot.md`](docs/competitors_swot.md)
- Use-case and ER diagrams: [`docs/diagrams.md`](docs/diagrams.md) (pictures: [`use_case.png`](docs/use_case.png), [`erd.png`](docs/erd.png))
- How we used AI: [`AI_USAGE.md`](AI_USAGE.md)

Technical docs:

- Architecture: [`src/docs/ARCHITECTURE.md`](src/docs/ARCHITECTURE.md)
- ER diagram of the real database: [`src/docs/ERD.md`](src/docs/ERD.md)
- Face check: [`src/docs/FACE_AUTH_RU.md`](src/docs/FACE_AUTH_RU.md)
- Frontend: [`src/docs/FRONTEND.md`](src/docs/FRONTEND.md)
- Repayment rules: [`src/docs/REPAYMENT_RULES.md`](src/docs/REPAYMENT_RULES.md)
- Test plan and report: [`TEST_PLAN.md`](src/docs/TEST_PLAN.md), [`TEST_REPORT.md`](src/docs/TEST_REPORT.md)

## Repository structure

```
README.md            this file
AI_USAGE.md          how we used AI tools
docs/                aim_objectives.md, competitors_swot.md, diagrams.md (+ PNG/SVG pictures, src/ diagram sources)
src/                 source code
  app/               FastAPI app: api/, web/, services/, db/, core/, face_auth/, payments/, repayment_rules/
  bot/               Telegram bot
  seed/              demo data (seed_demo.py, demo_data.json)
  tests/             pytest tests
  docs/              technical docs (architecture, ERD, face auth, frontend, repayment rules, test plan and report)
  .env.example       settings template (no secrets)
.gitignore           .env, *.db, models/, uploads/ and logs are never committed
```

No passwords or API keys are stored in the repository: the Telegram token and JWT secret go only into a local `.env`.
