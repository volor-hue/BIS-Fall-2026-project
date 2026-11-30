# ERD: Microfinance IS (Tulpar)

Схема совпадает с базой, которую создаёт сам код: `app/db/database.py` (`init_db()`), `app/payments/storage.py`,
`app/repayment_rules/storage.py`, `app/face_auth/storage.py`. Сверено с `PRAGMA table_info` / `foreign_key_list` (End-term).

Всего **25 таблиц** в двух схемах:

| Схема | Таблицы | Сколько |
|---|---|---|
| **1. Бизнес-данные** | ядро (Midterm): клиенты, сотрудники, работа, документы, заявки, проверки, кредиты, платежи; **погашение**: пени и досрочное погашение; **оплата**: карты, транзакции, QR; **поддержка**; **история изменений** | 17 |
| **2. Безопасность и Telegram** | проверка лица, сброс пароля, привязка Telegram | 8 |

Поля, которые мы **добавили** к ERD команды (Midterm) для регистрации и входа, помечены `added`:
`clients.email`, `password_hash`, `marital_status`, `created_at`, `password_changed_at`, `lang`, `employees.password_hash`,
`loan_applications.term_months`, `purpose`, `approval_type`, `created_at`.

> **Статус `Overdue` в базе не хранится.** В `repayments.status` только `Pending` / `Paid`. «Просрочен» вычисляется из
> `due_date` и сегодняшней даты (правило BR-1, `app/repayment_rules/rules.py`), поэтому отдельного поля или таблицы для него нет.

## 1. Бизнес-данные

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
    EARLY_PAYOFFS ||--|{ EARLY_PAYOFF_ITEMS : covers
    REPAYMENTS ||--o| EARLY_PAYOFF_ITEMS : "closed by"

    CLIENTS ||--o{ PAYMENT_CARDS : saves
    REPAYMENTS ||--o{ PAYMENT_TRANSACTIONS : "paid by"
    REPAYMENTS ||--o{ KASPI_QR_SESSIONS : "QR for"

    CLIENTS |o--o{ SUPPORT_TICKETS : writes
    EMPLOYEES |o--o{ SUPPORT_TICKETS : handles
    SUPPORT_TICKETS ||--o{ SUPPORT_REPLIES : has
    EMPLOYEES |o--o{ SUPPORT_REPLIES : answers

    CLIENTS ||--o{ CLIENT_CHANGES : "change history"
    EMPLOYEES |o--o{ CLIENT_CHANGES : makes
    SUPPORT_TICKETS |o..o{ CLIENT_CHANGES : "ticket_id, no FK"

    CLIENTS {
        int client_id PK
        string iin UK
        string full_name
        date birth_date
        string phone
        string address
        string email UK "added: login"
        string password_hash "added"
        string marital_status "added"
        datetime created_at "added"
        int password_changed_at "added: old sessions end"
        string lang "added: ru/kk/en/zh"
    }
    EMPLOYEES {
        int employee_id PK
        string full_name
        string role "admin / credit_officer"
        string login UK
        string password_hash "added"
    }
    EMPLOYMENT {
        int employment_id PK
        int client_id FK
        string employer_name
        string position
        decimal monthly_income
    }
    DOCUMENTS {
        int document_id PK
        int client_id FK
        string doc_type
        string file_path
        string file_hash "sha256"
    }
    LOAN_APPLICATIONS {
        int application_id PK
        int client_id FK
        int employee_id FK "nullable"
        decimal requested_amount
        int term_months "added"
        string purpose "added"
        string status
        string approval_type "added: Auto/Manual"
        datetime created_at "added"
    }
    CLIENT_CHECKS {
        int check_id PK
        int application_id FK
        string check_type
        string result_status
        datetime checked_at
    }
    LOANS {
        int loan_id PK
        int application_id FK,UK "1-to-1"
        decimal approved_amount
        decimal interest_rate
        date issue_date
    }
    REPAYMENTS {
        int payment_id PK
        int loan_id FK
        date due_date
        decimal amount_due
        string status "Pending/Paid; Overdue is computed"
    }
    REPAYMENT_PENALTIES {
        int payment_id PK,FK "1-to-1 with repayment"
        int days_overdue "BR-1, more than 0"
        decimal penalty_amount "BR-2: 0.5% a day, max 50%"
        datetime paid_at
    }
    EARLY_PAYOFFS {
        int payoff_id PK
        int loan_id FK,UK "BR-4: once per loan"
        decimal principal_paid
        decimal scheduled_left "for the saving shown"
        string method_detail
        string paid_by "client / employee"
        datetime paid_at
    }
    EARLY_PAYOFF_ITEMS {
        int payment_id PK,FK
        int payoff_id FK
    }
    PAYMENT_CARDS {
        int card_id PK
        int client_id FK
        string holder
        string brand
        string last4 "only 4 digits, no CVV"
        int exp_month
        int exp_year
        bool is_default
        datetime created_at
    }
    PAYMENT_TRANSACTIONS {
        int id PK
        int payment_id FK
        int client_id "kept for reports, no FK"
        string method "card/paypal/kaspi_qr/wechat_pay/manual"
        string method_detail
        decimal amount
        string paid_by "client / employee"
        datetime paid_at
    }
    KASPI_QR_SESSIONS {
        int id PK
        string qr_hash UK
        int payment_id FK
        int client_id "no FK"
        string provider "kaspi / wechat"
        decimal amount
        datetime expires_at "10 minutes"
        datetime used_at "one-time"
        datetime created_at
    }
    SUPPORT_TICKETS {
        int ticket_id PK
        int client_id FK "NULL = guest"
        string guest_name
        string guest_contact
        string topic "loan/payment/login_biometrics/personal_info/other"
        string subject
        string message
        string status "new / in_progress / closed"
        int employee_id FK "nullable"
        datetime created_at
        datetime updated_at
    }
    SUPPORT_REPLIES {
        int reply_id PK
        int ticket_id FK
        string author_role "client / employee"
        int employee_id FK "nullable"
        string message
        datetime created_at
    }
    CLIENT_CHANGES {
        int change_id PK
        int client_id FK
        string field
        string old_value
        string new_value
        int employee_id FK "nullable"
        string reason
        int ticket_id "no FK"
        datetime changed_at
    }
```

## 2. Безопасность и Telegram

Эти таблицы нужны для входа и защиты (проверка лица, сброс пароля) и для бота. Они хранят **хэши и одноразовые коды**,
а не фото и не сами коды. К процессу «заявка → кредит → платежи» они не относятся, поэтому вынесены в отдельную схему.

```mermaid
erDiagram
    CLIENTS ||--o{ FACE_REFERENCES : "face prints"
    CLIENTS ||--o{ FACE_TOKENS : "one-time code"
    CLIENTS ||--o{ FACE_CHALLENGES : "head turns"
    CLIENTS |o--o{ PASSWORD_RESETS : "reset by face"
    CLIENTS ||--o| TELEGRAM_LINKS : "linked bot"
    CLIENTS ||--o{ TELEGRAM_PAIRING_CODES : "pairing code"

    CLIENTS {
        int client_id PK
    }
    FACE_REFERENCES {
        int id PK
        int client_id FK
        string kind "front / left / right"
        string embedding "numbers, not a photo"
        decimal yaw
        datetime created_at
    }
    FACE_TOKENS {
        int id PK
        int client_id FK
        string token_hash UK
        datetime expires_at
        datetime used_at
        datetime created_at
    }
    FACE_CHALLENGES {
        int id PK
        int client_id FK
        string challenge_hash UK
        string steps "JSON: left, right"
        string anchor "wiped after use"
        datetime expires_at
        datetime used_at
        datetime created_at
    }
    FACE_ENROLLMENTS {
        int id PK
        string challenge_hash UK
        string steps
        string status
        string token_hash UK
        string refs "until registration ends"
        datetime expires_at
        datetime created_at
    }
    PASSWORD_RESETS {
        int reset_row_id PK
        string reset_hash UK
        int client_id FK "NULL = unknown account"
        string status
        int attempts
        string token_hash UK
        datetime expires_at
        datetime created_at
    }
    TELEGRAM_LINKS {
        int link_id PK
        int client_id FK,UK "one client, one Telegram"
        int telegram_user_id UK
        datetime linked_at
    }
    TELEGRAM_PAIRING_CODES {
        int code_id PK
        int client_id FK
        string code_hash UK
        datetime created_at
        datetime expires_at
        datetime consumed_at
    }
    TELEGRAM_LINK_ATTEMPTS {
        int attempt_id PK
        int telegram_user_id
        datetime attempted_at
        bool success "protection from guessing codes"
    }
```

`FACE_ENROLLMENTS` не связана с клиентом: биометрию снимают **до** регистрации, когда клиента ещё нет
(после регистрации отпечатки переносятся в `FACE_REFERENCES`). `TELEGRAM_LINK_ATTEMPTS` хранит попытки по Telegram ID, не по клиенту.

## Связи и правила удаления

| Связь | Тип | FOREIGN KEY | При удалении родителя |
|-------|-----|-------------|------------------------|
| clients → employment (has) | 1 : N | `employment.client_id → clients.client_id` | CASCADE |
| clients → documents (uploads) | 1 : N | `documents.client_id → clients.client_id` | CASCADE |
| clients → loan_applications (submits) | 1 : N | `loan_applications.client_id → clients.client_id` | CASCADE |
| employees → loan_applications (reviews) | 0..1 : N | `loan_applications.employee_id → employees.employee_id` (может быть NULL) | SET NULL |
| loan_applications → client_checks (gets) | 1 : N | `client_checks.application_id → loan_applications.application_id` | CASCADE |
| loan_applications → loans (becomes) | 1 : 0..1 | `loans.application_id` (UNIQUE) → `loan_applications.application_id` | CASCADE |
| loans → repayments (has) | 1 : N | `repayments.loan_id → loans.loan_id` | CASCADE |
| repayments → repayment_penalties (late fee) | 1 : 0..1 | `repayment_penalties.payment_id` (PK) → `repayments.payment_id` | CASCADE |
| loans → early_payoffs (closed early) | 1 : 0..1 | `early_payoffs.loan_id` (UNIQUE) → `loans.loan_id` | CASCADE |
| early_payoffs → early_payoff_items (covers) | 1 : N | `early_payoff_items.payoff_id → early_payoffs.payoff_id` | CASCADE |
| repayments → early_payoff_items (closed by) | 1 : 0..1 | `early_payoff_items.payment_id` (PK) → `repayments.payment_id` | CASCADE |
| clients → payment_cards (saves) | 1 : N | `payment_cards.client_id → clients.client_id` | CASCADE |
| repayments → payment_transactions (paid by) | 1 : N | `payment_transactions.payment_id → repayments.payment_id` | CASCADE |
| repayments → kaspi_qr_sessions (QR for) | 1 : N | `kaspi_qr_sessions.payment_id → repayments.payment_id` | CASCADE |
| clients → support_tickets (writes) | 0..1 : N | `support_tickets.client_id → clients.client_id` (NULL = гость) | CASCADE |
| employees → support_tickets (handles) | 0..1 : N | `support_tickets.employee_id → employees.employee_id` | SET NULL |
| support_tickets → support_replies (has) | 1 : N | `support_replies.ticket_id → support_tickets.ticket_id` | CASCADE |
| employees → support_replies (answers) | 0..1 : N | `support_replies.employee_id → employees.employee_id` | SET NULL |
| clients → client_changes (change history) | 1 : N | `client_changes.client_id → clients.client_id` | CASCADE |
| employees → client_changes (makes) | 0..1 : N | `client_changes.employee_id → employees.employee_id` | SET NULL |
| clients → face_references / face_tokens / face_challenges | 1 : N | `<table>.client_id → clients.client_id` | CASCADE |
| clients → password_resets (reset by face) | 0..1 : N | `password_resets.client_id → clients.client_id` (NULL = такого аккаунта нет) | CASCADE |
| clients → telegram_links (linked bot) | 1 : 0..1 | `telegram_links.client_id` (UNIQUE) → `clients.client_id` | CASCADE |
| clients → telegram_pairing_codes (pairing code) | 1 : N | `telegram_pairing_codes.client_id → clients.client_id` | CASCADE |

**Связи без FOREIGN KEY** (номер хранится, но база его не проверяет; на схеме — пунктир или пометка `no FK`):

| Поле | На что указывает | Почему так / что может случиться |
|---|---|---|
| `client_changes.ticket_id` | `support_tickets.ticket_id` | Если удалить обращение, в истории изменений останется номер несуществующего обращения. Можно добавить FK с `ON DELETE SET NULL`. |
| `payment_transactions.client_id` | `clients.client_id` | Хранится для удобства отчётов; клиента можно найти и через платёж → кредит → заявку. |
| `kaspi_qr_sessions.client_id` | `clients.client_id` | QR создаёт только владелец кредита; номер нужен, чтобы проверить, что оплачивает тот же клиент. |

Внешние ключи в SQLite работают только после `PRAGMA foreign_keys = ON`. Это включается в `database.get_connection()` для каждого соединения.

Типы в SQLite: `decimal` хранится как `REAL`, `date`/`datetime` хранятся как `TEXT` в формате ISO (`2026-11-02`, `2026-11-02 15:00:00`),
`bool` — как `INTEGER` 0/1, `clients.password_changed_at` — `INTEGER` (время в секундах).
