# AI usage: TulparCredit

We used AI tools as helpers. Every AI result was read by a team member, run locally and covered by tests
before it was committed. Nobody committed AI code they could not explain.

## Tools

| Tool | Who used it | What for |
|---|---|---|
| Grok Bot (AI coding assistant in the Cursor app) | 24B031890 (dantemustd1e) | Implementing and testing backend features, writing tests, help with structuring and formatting documentation and diagram drafts, generating the Tulpar logo and UI mock-ups, web research for the competitor analysis |
| `<tool name>` | 24B031064 (Fankemp) | `<what for: e.g. JWT, layers, Tailwind frontend base>` |
| `<tool name>` | 24B031863 (volor-hue) | `<what for>` |
| `<tool name>` | 24B031771 (nurdqulet) | `<what for: e.g. repayment rules, diagrams>` |
| `<tool name>` | 24B031820 (IssabekovGalymzhan) | `<what for: e.g. tests, test plan>` |

## Details: backend features (24B031890)

| Task | What the AI gave | What I checked or changed |
|---|---|---|
| Face check + liveness (`app/face_auth/`) | Help to choose and apply existing open-source models (YuNet face detector + SFace recognizer from the OpenCV Zoo, run through OpenCV), head-turn liveness math, `face_token` gate. The open-source models were integrated into our backend | Checked on real photos with the real models (same person ≈ 0.81–0.82, different people ≈ 0.17–0.23; turn right −1.46, left +0.31, see `mfo-prototype/docs/FACE_AUTH_RU.md`); added mirror handling (flipped vector, `FACE_CAMERA_MIRRORED`) because the camera preview is mirrored; unit tests with made-up points (`tests/test_face_liveness.py`) |
| Payments (`app/payments/`) | Luhn check, card brand detection, Kaspi QR / WeChat QR demos | Checked with test cards (4242 4242 4242 4242, 5555 5555 5555 4444) and a typo in one digit; made sure only brand + last 4 digits are stored; QR is one-time, 10 minutes, only for its own payment (`tests/test_payments.py`, `test_wechat_pay.py`) |
| i18n EN + 中文 (`app/web/i18n.py`, `locales/`) | Language choice from cookie / `Accept-Language`, EN and ZH texts | Added a test that all 4 files have the same keys and placeholders; checked pages in every language; Kazakh texts were later proofread by a teammate (commit 672c42f) |
| Password reset by face, support tickets, profile, admin search and client edit | Endpoints, services, tests | Checked that the reset answer is the same for every account, old sessions are revoked, IIN is masked in search, only admin can delete / change IIN; ran the full test suite before every commit |
| Documentation (this file, README, docs/, reports) | Help with structure, formatting and diagram drafts | The team reviewed and corrected the content: facts checked against `git log` and the real schema, competitor facts only from linked sources |
| Logo and UI mock-ups | Generated images (Tulpar winged horse) | The team picked the final logo; the hand-made SVG version was dropped because it looked worse |

## What AI was NOT used for

- No real personal data, passwords or API keys were given to AI tools. Demo data is made up.
- Final decisions (features, design, what to commit) were made by the team.

## How we checked AI output

1. Read the diff before committing.
2. Run `python -m pytest -q` (30.11.2026, main ed1aa5c: 462 passed, 2 xfailed).
3. Run the site locally and click through the changed pages.
4. Facts in docs (competitors, numbers) only with a source link.
