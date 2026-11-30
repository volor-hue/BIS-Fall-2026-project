# Diagrams: Tulpar

1. [Use-case diagram](#use-case-diagram-tulpar)
2. [ER diagram](#er-diagram-tulpar-current-schema)
3. [Architecture (extra)](#architecture-extra)

Pictures are separate files in this folder (`use_case.png`, `erd.png`, `erd.svg`, `erd_compact.png`, `architecture.png`); diagram sources are in `docs/src/`.

## Use-case diagram: Tulpar

![Use-case diagram](use_case.png)

Picture: `docs/use_case.png` (drawn by `docs/src/use_case_draw.py`). The same diagram as PlantUML text is at the
end of the use-case section (and in `docs/src/use_case.puml`), so it can be edited and re-rendered with any PlantUML tool.

### Actors (5)

| Actor | Who |
|---|---|
| Client | A registered person who wants a microloan |
| Guest | A person who is not logged in (new user, or a client who forgot the password / cannot log in) |
| Credit officer | Employee who reviews applications, searches clients and answers support |
| Admin | A credit officer with extra rights: delete a client, reset biometrics, change IIN |
| Telegram bot | External system: notices to linked clients, `/find` for staff |

### Use cases (18 + 1 included)

| # | Use case | Actors | Where in the code (`src/`) |
|---|---|---|---|
| UC1 | Register with face biometrics | Guest | `/register`, `app/api/auth.py`, `app/face_auth/` |
| UC2 | Log in (JWT) | Client | `/login`, `app/core/security.py` |
| UC3 | Reset password by face | Guest | `/forgot-password`, `app/api/password_reset.py` |
| UC4 | Apply for a loan | Client | `POST /api/applications`, `app/face_auth/gate.py` |
| UC5 | View loans and repayment schedule | Client | `/dashboard`, `app/api/loans.py` |
| UC6 | Pay: card / PayPal / Kaspi QR / WeChat Pay (demo) | Client | `app/payments/` |
| UC7 | Early payoff | Client | `app/repayment_rules/` |
| UC8 | View profile, edit phone / e-mail | Client | `/profile`, `app/api/profile.py` |
| UC9 | Write to support, read the dialog | Client, Guest | `/support/my`, `/support`, `app/api/support.py` |
| UC10 | Switch language RU / KZ / EN / 中文 | all | `/lang/{code}`, `app/web/i18n.py` |
| UC11 | Approve / reject applications | Credit officer | `/admin/applications` |
| UC12 | Search clients (name, ID, IIN, phone, e-mail) | Credit officer; Telegram bot `/find` (name only) | `/admin/search`, `app/db/search.py` |
| UC13 | Answer support tickets | Credit officer | `/admin/support` |
| UC14 | Edit client card (with change history) | Credit officer (IIN: admin only) | `PATCH /api/clients/{id}`, `app/services/client_edit.py` |
| UC15 | View portfolio statistics | Credit officer | `/admin`, `GET /api/analytics/portfolio` |
| UC16 | Delete client / reset biometrics | Admin | `app/api/admin.py` |
| UC17 | Link Telegram, get notices | Client, Telegram bot | `bot/` |
| UC18 | Employee log in | Credit officer, Admin | `/login`, `app/web/pages.py` |
| (incl.) | Verify face (match + liveness turns), «include» of UC1, UC3, UC4 | — | `app/face_auth/service.py`, `liveness.py` |

### Source (PlantUML)

```plantuml
@startuml
left to right direction
actor Client
actor "Guest\n(not logged in)" as Guest
actor "Credit officer" as Officer
actor Admin
actor "Telegram bot" as Bot <<system>>
Admin --|> Officer

rectangle "Tulpar microfinance IS" {
  usecase "Register with face biometrics" as UC1
  usecase "Log in (JWT)" as UC2
  usecase "Reset password by face" as UC3
  usecase "Apply for a loan" as UC4
  usecase "View loans and schedule" as UC5
  usecase "Pay: card / PayPal / Kaspi QR / WeChat" as UC6
  usecase "Early payoff" as UC7
  usecase "View profile, edit phone / e-mail" as UC8
  usecase "Write to support, read the dialog" as UC9
  usecase "Switch language RU/KZ/EN/ZH" as UC10
  usecase "Approve / reject applications" as UC11
  usecase "Search clients" as UC12
  usecase "Answer support tickets" as UC13
  usecase "Edit client card (history)" as UC14
  usecase "View portfolio statistics" as UC15
  usecase "Delete client / reset biometrics" as UC16
  usecase "Link Telegram, get notices" as UC17
  usecase "Employee log in" as UC18
  usecase "Verify face (match + liveness)" as FACE
}
Client --> UC2
Client --> UC4
Client --> UC5
Client --> UC6
Client --> UC7
Client --> UC8
Client --> UC9
Client --> UC10
Client --> UC17
Guest --> UC1
Guest --> UC3
Guest --> UC9
Guest --> UC10
Officer --> UC18
Officer --> UC11
Officer --> UC12
Officer --> UC13
Officer --> UC14
Officer --> UC15
Admin --> UC16
UC17 <-- Bot
UC12 <-- Bot
UC1 ..> FACE : <<include>>
UC3 ..> FACE : <<include>>
UC4 ..> FACE : <<include>>
@enduml
```

## ER diagram: Tulpar (current schema)

![ER diagram](erd.png)

Picture: `docs/erd.png` (also `docs/erd.svg`; a keys-only version for the report: `docs/erd_compact.png`), rendered from the Mermaid source below with
`npx @mermaid-js/mermaid-cli -i docs/src/erd.mmd -o docs/erd.png`. GitHub also shows the Mermaid block directly.

The schema was read from a fresh database created by the app itself (`PRAGMA table_info` / `foreign_key_list`),
commit `65197ff` on `main`, 30.11.2026. **25 tables.** SQLite checks foreign keys because every
connection runs `PRAGMA foreign_keys = ON` (`app/db/database.py`).

| Group | Tables | Created in |
|---|---|---|
| Core (team ERD) | clients, employees, employment, documents, loan_applications, client_checks, loans, repayments | `app/db/database.py` |
| Repayment rules | repayment_penalties, early_payoffs, early_payoff_items | `app/repayment_rules/storage.py` |
| Payments | payment_cards, payment_transactions, kaspi_qr_sessions (Kaspi QR and WeChat Pay, column `provider`) | `app/payments/storage.py` |
| Face biometrics | face_references, face_tokens, face_challenges, face_enrollments | `app/face_auth/storage.py` |
| Password reset | password_resets | `app/db/database.py` |
| Support | support_tickets, support_replies | `app/db/database.py` |
| Personal data changes | client_changes | `app/db/database.py` |
| Telegram | telegram_links, telegram_pairing_codes, telegram_link_attempts | `app/db/database.py` |

Notes:
- PK = primary key, FK = foreign key, UK = unique.
- `loans.application_id` is UNIQUE: one application becomes at most one loan (1 : 0..1).
- `telegram_links.client_id` and `telegram_user_id` are UNIQUE: one client, one Telegram account.
- No secrets are stored in clear: passwords are stored as a SHA-256 hash (simplified for the prototype, bcrypt/argon2 is planned), tokens / QR codes / reset ids are stored as SHA-256,
  cards keep only brand + last 4 digits + expiry, faces are stored as 128-number SFace vectors (no photos).
- Columns without a database FK (checked in code): `payment_transactions.client_id`, `kaspi_qr_sessions.client_id`,
  `client_changes.ticket_id`, `face_enrollments` (no client yet: the face is enrolled before the account exists),
  `telegram_link_attempts.telegram_user_id` (rate limit counter).
- The same 25 tables with field-by-field notes (in Russian): `src/docs/ERD.md` (by the Systems Analysis member, commit d527c9a).

```mermaid
erDiagram
    CLIENTS ||--o{ EMPLOYMENT : has
    CLIENTS ||--o{ DOCUMENTS : uploads
    CLIENTS ||--o{ LOAN_APPLICATIONS : submits
    EMPLOYEES |o--o{ LOAN_APPLICATIONS : reviews
    LOAN_APPLICATIONS ||--o{ CLIENT_CHECKS : gets
    LOAN_APPLICATIONS ||--o| LOANS : becomes
    LOANS ||--o{ REPAYMENTS : has
    REPAYMENTS ||--o| REPAYMENT_PENALTIES : "late fee"
    LOANS ||--o| EARLY_PAYOFFS : "closed early"
    EARLY_PAYOFFS ||--o{ EARLY_PAYOFF_ITEMS : covers
    REPAYMENTS ||--o| EARLY_PAYOFF_ITEMS : "in payoff"
    REPAYMENTS ||--o{ PAYMENT_TRANSACTIONS : "paid by"
    REPAYMENTS ||--o{ KASPI_QR_SESSIONS : "QR for"
    CLIENTS ||--o{ PAYMENT_CARDS : saves
    CLIENTS ||--o{ FACE_REFERENCES : "face vectors"
    CLIENTS ||--o{ FACE_TOKENS : "gets token"
    CLIENTS ||--o{ FACE_CHALLENGES : "liveness"
    CLIENTS ||--o{ PASSWORD_RESETS : "reset by face"
    CLIENTS ||--o{ SUPPORT_TICKETS : opens
    EMPLOYEES |o--o{ SUPPORT_TICKETS : handles
    SUPPORT_TICKETS ||--o{ SUPPORT_REPLIES : has
    EMPLOYEES |o--o{ SUPPORT_REPLIES : writes
    CLIENTS ||--o{ CLIENT_CHANGES : "history"
    EMPLOYEES |o--o{ CLIENT_CHANGES : "made by"
    CLIENTS ||--o| TELEGRAM_LINKS : "linked to"
    CLIENTS ||--o{ TELEGRAM_PAIRING_CODES : "pairing code"

    CLIENTS {
        int client_id PK
        text iin UK
        text full_name
        text birth_date
        text phone
        text address
        text email UK
        text password_hash
        text marital_status
        text created_at
        int password_changed_at
        text lang
    }
    EMPLOYEES {
        int employee_id PK
        text full_name
        text role "admin / credit_officer"
        text login UK
        text password_hash
    }
    EMPLOYMENT {
        int employment_id PK
        int client_id FK
        text employer_name
        text position
        real monthly_income
    }
    DOCUMENTS {
        int document_id PK
        int client_id FK
        text doc_type
        text file_path
        text file_hash
    }
    LOAN_APPLICATIONS {
        int application_id PK
        int client_id FK
        int employee_id FK
        real requested_amount
        int term_months
        text purpose
        text status
        text approval_type "Auto / Manual"
        text created_at
    }
    CLIENT_CHECKS {
        int check_id PK
        int application_id FK
        text check_type
        text result_status
        text checked_at
    }
    LOANS {
        int loan_id PK
        int application_id FK,UK
        real approved_amount
        real interest_rate
        text issue_date
    }
    REPAYMENTS {
        int payment_id PK
        int loan_id FK
        text due_date
        real amount_due
        text status
    }
    REPAYMENT_PENALTIES {
        int payment_id PK,FK
        int days_overdue
        real penalty_amount
        text paid_at
    }
    EARLY_PAYOFFS {
        int payoff_id PK
        int loan_id FK,UK
        real principal_paid
        real scheduled_left
        text method_detail
        text paid_by
        text paid_at
    }
    EARLY_PAYOFF_ITEMS {
        int payment_id PK,FK
        int payoff_id FK
    }
    PAYMENT_CARDS {
        int card_id PK
        int client_id FK
        text holder
        text brand
        text last4
        int exp_month
        int exp_year
        int is_default
        text created_at
    }
    PAYMENT_TRANSACTIONS {
        int id PK
        int payment_id FK
        int client_id
        text method "card/paypal/kaspi_qr/wechat_pay/manual"
        text method_detail
        real amount
        text paid_by
        text paid_at
    }
    KASPI_QR_SESSIONS {
        int id PK
        text qr_hash UK
        int payment_id FK
        int client_id
        text provider "kaspi / wechat"
        real amount
        text expires_at
        text used_at
        text created_at
    }
    FACE_REFERENCES {
        int id PK
        int client_id FK
        text kind "front/right/left"
        text embedding "128-d SFace vector"
        real yaw
        text created_at
    }
    FACE_TOKENS {
        int id PK
        int client_id FK
        text token_hash UK
        text expires_at
        text used_at
        text created_at
    }
    FACE_CHALLENGES {
        int id PK
        int client_id FK
        text challenge_hash UK
        text steps
        text anchor
        text expires_at
        text used_at
        text created_at
    }
    FACE_ENROLLMENTS {
        int id PK
        text challenge_hash UK
        text steps
        text status
        text token_hash
        text refs
        text expires_at
        text created_at
    }
    PASSWORD_RESETS {
        int reset_row_id PK
        text reset_hash UK
        int client_id FK
        text status
        int attempts
        text token_hash UK
        text expires_at
        text created_at
    }
    SUPPORT_TICKETS {
        int ticket_id PK
        int client_id FK "NULL = guest"
        text guest_name
        text guest_contact
        text topic
        text subject
        text message
        text status "new/in_progress/closed"
        int employee_id FK
        text created_at
        text updated_at
    }
    SUPPORT_REPLIES {
        int reply_id PK
        int ticket_id FK
        text author_role
        int employee_id FK
        text message
        text created_at
    }
    CLIENT_CHANGES {
        int change_id PK
        int client_id FK
        text field
        text old_value
        text new_value
        int employee_id FK
        text reason
        int ticket_id
        text changed_at
    }
    TELEGRAM_LINKS {
        int link_id PK
        int client_id FK,UK
        int telegram_user_id UK
        text linked_at
    }
    TELEGRAM_PAIRING_CODES {
        int code_id PK
        int client_id FK
        text code_hash UK
        text created_at
        text expires_at
        text consumed_at
    }
    TELEGRAM_LINK_ATTEMPTS {
        int attempt_id PK
        int telegram_user_id
        text attempted_at
        int success
    }
```

## Architecture (extra)

![Architecture](architecture.png)

Picture: `docs/architecture.png`, rendered from `docs/src/architecture.mmd`.
