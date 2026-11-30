# AI usage: TulparCredit

We used AI tools as helpers. Every AI result was read by a team member, run locally and covered by tests
before it was committed. Nobody committed AI code they could not explain.

## Tools

| Tool | Who used it | What for |
|---|---|---|
| Grok Bot (AI coding assistant in the Cursor app) | 24B031890 (dantemustd1e) | Implementing and testing backend features, writing tests, help with structuring and formatting documentation and diagram drafts, generating the Tulpar logo and UI mock-ups, web research for the competitor analysis |
| Claude Code | 24B031064 (Fankemp) | JWT login and role checks with tests, splitting the app into layers, analysis and fix of the rate-limit bug, frontend foundation and a first draft of the Kazakh texts |
| Grok Bot (AI assistant); Cursor cloud agent for the README live-URL commit | 24B031863 (volor-hue) | Code drafts and explanations of FastAPI, sqlite3, pytest and aiogram for the first prototype, tests and Telegram bot; deploy steps (systemd, nginx, Certbot); README edit; report draft |
| Claude | 24B031771 (nurdqulet) | First version of the repayment rules code (`rules.py`, early payoff endpoint, tests) from his table of rules; code and tests for the error pages and the dashboard rules block; help with the Pay-button bug on phones; ERD built from the database tables; suggested fixes for the Kazakh texts |
| Claude | 24B031820 (IssabekovGalymzhan) | Test plan and first tests, first version of `portfolio_report()` (analytics), draft structure of the test plan and test report |

## Details: backend features (24B031890)

| Task | What the AI gave | What I checked or changed |
|---|---|---|
| Face check + liveness (`app/face_auth/`) | Help to choose and apply existing open-source models (YuNet face detector + SFace recognizer from the OpenCV Zoo, run through OpenCV), head-turn liveness math, `face_token` gate. The open-source models were integrated into our backend | Checked on real photos with the real models (same person ≈ 0.81–0.82, different people ≈ 0.17–0.23; turn right −1.46, left +0.31, see `src/docs/FACE_AUTH_RU.md`); added mirror handling (flipped vector, `FACE_CAMERA_MIRRORED`) because the camera preview is mirrored; unit tests with made-up points (`tests/test_face_liveness.py`) |
| Payments (`app/payments/`) | Luhn check, card brand detection, Kaspi QR / WeChat QR demos | Checked with test cards (4242 4242 4242 4242, 5555 5555 5555 4444) and a typo in one digit; made sure only brand + last 4 digits are stored; QR is one-time, 10 minutes, only for its own payment (`tests/test_payments.py`, `test_wechat_pay.py`) |
| i18n EN + 中文 (`app/web/i18n.py`, `locales/`) | Language choice from cookie / `Accept-Language`, EN and ZH texts | Added a test that all 4 files have the same keys and placeholders; checked pages in every language; Kazakh texts were later proofread by a teammate (commit 672c42f) |
| Password reset by face, support tickets, profile, admin search and client edit | Endpoints, services, tests | Checked that the reset answer is the same for every account, old sessions are revoked, IIN is masked in search, only admin can delete / change IIN; ran the full test suite before every commit |
| Documentation (this file, README, docs/, reports) | Help with structure, formatting and diagram drafts | The team reviewed and corrected the content: facts checked against `git log` and the real schema, competitor facts only from linked sources |
| Logo and UI mock-ups | Generated images (Tulpar winged horse) | The team picked the final logo; the hand-made SVG version was dropped because it looked worse |

## Details: other team members (from their individual reports)

| Who | Task | What the AI gave | What was checked or changed |
|---|---|---|---|
| 24B031064 | JWT login and API protection | Code for token and role checks, tests | Decided that every endpoint must be protected by role; merged only after the 51 tests passed; on the running site the API answered 401 without a token |
| 24B031064 | Splitting the code into layers | File moves, new modules, updated imports | Compared tests before and after (199 passed before, all passed after); got the list of deleted files from git: 5 files removed, content moved, nothing lost |
| 24B031064 | Rate-limit bug | Analysis of how slowapi finds routes, a fix | The bug was found by an automated test (61st request gave 200, not 429); the same test protects the fix |
| 24B031064 | Frontend foundation and Kazakh texts | Theme, components, pages, first Kazakh draft | Reviewed pages on the running site; the Kazakh draft was proofread by a teammate (18 fixes); the API button visible to all users was recorded as a security issue |
| 24B031863 | Prototype, tests, Telegram bot | Code drafts; explanations of FastAPI, sqlite3, pytest, aiogram | Checked the database against the ERD, ran the tests and the app, kept only what he can explain |
| 24B031863 | Server setup, README URL, report | Deploy steps (systemd, nginx, Certbot), README edit, report draft | Ran the server commands himself, opened the live site, checked every link in the report |
| 24B031771 | Repayment rules | First version of `rules.py`, the early payoff endpoint and 11 tests, from his table of rules | He wrote the rules and chose the numbers, checked the results on the site, decided that Overdue is calculated from the date, not stored; later compared the penalty with the Law on Microfinance Activities |
| 24B031771 | Error pages, phone check, rules block | Code and tests; help with the Pay-button bug | Checked 14 pages at 375 px, compared screenshots before and after, kept the team's /admin redirect (test_jwt.py) and existing CSS classes, checked that the tests pass |
| 24B031771 | ER diagram and Kazakh texts | New ERD from the database tables; 32 suggested Kazakh fixes | Checked tables and relations against the code; read every Kazakh fix as a Kazakh speaker: kept 18, rejected 14 (672c42f) |
| 24B031820 | Test plan and first tests | Base of the tests and the plan | Ran all tests, read the failures and fixed the tests that did not match the code |
| 24B031820 | Analytics module | First version of `portfolio_report()` | Tested it on fixed data and on an empty database, fixed the crash (commit cd450cb) |
| 24B031820 | Test plan and report text | Draft with the structure | Filled in only real results and marked unchecked items "not checked" |

## What AI was NOT used for

- No real personal data, passwords or API keys were given to AI tools. Demo data is made up.
- Final decisions (features, design, what to commit) were made by the team.

## How we checked AI output

1. Read the diff before committing.
2. Run `python -m pytest -q` (30.11.2026, main 27a95c9: 462 passed, 2 xfailed).
3. Run the site locally and click through the changed pages.
4. Facts in docs (competitors, numbers) only with a source link.
