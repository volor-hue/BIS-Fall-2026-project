# app/db/database.py
# ------------------------------------------------------------
# The database layer: EVERY SQL query of the web app lives here (nothing above this layer
# writes SQL; the services and the API call these functions).
# We use Python's built-in "sqlite3" module (no ORM, no SQLAlchemy).
# The whole database is ONE file: mfo.db (created automatically).
#
# The tables follow the team's ERD (see docs/ERD.md):
#   clients 1--* employment      (a client "has" jobs)
#   clients 1--* documents       (a client "uploads" documents)
#   clients 1--* loan_applications (a client "submits" applications)
#   employees 1--* loan_applications (an employee "reviews" applications)
#   loan_applications 1--* client_checks (an application "gets" checks)
#   loan_applications 1--1 loans (an approved application "becomes" a loan)
#   loans 1--* repayments        (a loan "has" monthly payments)
#
# Additive Telegram tables (not part of the business ERD, same mfo.db file):
#   clients 1--1 telegram_links
#   clients 1--* telegram_pairing_codes
#   telegram_link_attempts (keyed by Telegram user id, no client foreign key)
# Face-check and payment tables are created by app/face_auth/storage.py and app/payments/storage.py.
#
# End-term additions (created here by init_db, SQL in app/db/support.py and app/db/password_resets.py):
#   clients 1--* support_tickets 1--* support_replies   (support; a ticket may also come from a guest)
#   clients 1--* password_resets                        (password reset by face, one-time)
#   clients.password_changed_at                         (old login tokens stop working after a reset)
# init_db() is idempotent: CREATE TABLE IF NOT EXISTS upgrades an existing file.
# ------------------------------------------------------------
import os
import sqlite3

from app.core import config
from app.core.security import hash_password

# The file name is a setting (MFO_DB, see app/core/config.py); tests point it at a temp file.
DB_FILE = config.DB_FILE

# Default employee (created on first start). See README_RUN.md.
ADMIN_LOGIN = "admin"
ADMIN_PASSWORD = "admin123"


def get_connection():
    # sqlite3.connect() opens the file (and creates it if it does not exist).
    conn = sqlite3.connect(DB_FILE)
    # row_factory = sqlite3.Row lets us read columns by name: row["iin"]
    conn.row_factory = sqlite3.Row
    # IMPORTANT: SQLite checks FOREIGN KEY rules only if we switch them on,
    # and this must be done for EVERY new connection.
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def bind_database_path():
    """Bot and operator CLI: read .env, then point DB_FILE at MFO_DB.

    Call this at process start (bot, operator CLI), before opening the database.
    The web app does not call it: run.py exports MFO_DB before uvicorn so both sides
    open the same absolute file.
    """
    global DB_FILE
    config.load_local_env()
    configured = os.environ.get("MFO_DB", "").strip()
    if configured:
        DB_FILE = configured
    return os.path.abspath(DB_FILE)


SUPPORT_AND_RESET_SCHEMA = """
    -- SUPPORT_TICKETS: a question from a client (client_id) or from a guest who cannot log in
    -- (client_id NULL, guest_name + guest_contact). Answered by employees in /admin.
    CREATE TABLE IF NOT EXISTS support_tickets (
        ticket_id     INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id     INTEGER,                         -- NULL = guest (public form)
        guest_name    TEXT,
        guest_contact TEXT,
        topic         TEXT NOT NULL CHECK (topic IN ('loan', 'payment', 'login_biometrics', 'personal_info', 'other')),
        subject       TEXT NOT NULL,
        message       TEXT NOT NULL,
        status        TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new', 'in_progress', 'closed')),
        employee_id   INTEGER,                         -- who took it last
        created_at    TEXT NOT NULL,
        updated_at    TEXT NOT NULL,
        FOREIGN KEY (client_id)   REFERENCES clients (client_id)     ON DELETE CASCADE,
        FOREIGN KEY (employee_id) REFERENCES employees (employee_id) ON DELETE SET NULL
    );
    CREATE INDEX IF NOT EXISTS idx_support_tickets_status ON support_tickets (status, updated_at);

    -- SUPPORT_REPLIES: the conversation of one ticket (author: client or employee).
    CREATE TABLE IF NOT EXISTS support_replies (
        reply_id    INTEGER PRIMARY KEY AUTOINCREMENT,
        ticket_id   INTEGER NOT NULL,
        author_role TEXT NOT NULL CHECK (author_role IN ('client', 'employee')),
        employee_id INTEGER,
        message     TEXT NOT NULL,
        created_at  TEXT NOT NULL,
        FOREIGN KEY (ticket_id)   REFERENCES support_tickets (ticket_id) ON DELETE CASCADE,
        FOREIGN KEY (employee_id) REFERENCES employees (employee_id)     ON DELETE SET NULL
    );

    -- PASSWORD_RESETS: "forgot password" by face. Only SHA-256 hashes of the random ids are stored.
    -- client_id is NULL when the entered e-mail/phone/IIN matched nobody (the answer looks the same).
    CREATE TABLE IF NOT EXISTS password_resets (
        reset_row_id INTEGER PRIMARY KEY AUTOINCREMENT,
        reset_hash   TEXT NOT NULL UNIQUE,             -- SHA-256 of reset_id (the browser keeps reset_id)
        client_id    INTEGER,
        status       TEXT NOT NULL,                    -- started -> verified -> done
        attempts     INTEGER NOT NULL DEFAULT 0,       -- face attempts in this reset
        token_hash   TEXT UNIQUE,                      -- SHA-256 of the one-time reset_token (after the face check)
        expires_at   TEXT NOT NULL,                    -- UTC 'YYYY-MM-DDTHH:MM:SS'
        created_at   TEXT NOT NULL,
        FOREIGN KEY (client_id) REFERENCES clients (client_id) ON DELETE CASCADE
    );
"""


def init_db():
    conn = get_connection()

    # executescript() runs several SQL commands at once.
    # CREATE TABLE IF NOT EXISTS -> create the table only the first time.
    #
    # FOREIGN KEY (x) REFERENCES other(y) -> x must be an existing id in "other".
    # ON DELETE CASCADE  -> if the parent row is deleted, child rows are deleted too.
    # ON DELETE SET NULL -> if the parent is deleted, the link becomes empty (NULL).
    conn.executescript("""
        -- CLIENTS: columns from the ERD + 4 extra columns we need for
        -- registration and login: email, password_hash, marital_status, created_at.
        CREATE TABLE IF NOT EXISTS clients (
            client_id      INTEGER PRIMARY KEY AUTOINCREMENT,
            iin            TEXT NOT NULL UNIQUE,      -- UK in the ERD
            full_name      TEXT NOT NULL,
            birth_date     TEXT,                      -- 'YYYY-MM-DD'
            phone          TEXT,
            address        TEXT,
            email          TEXT NOT NULL UNIQUE,      -- added: login
            password_hash  TEXT NOT NULL,             -- added: login
            marital_status TEXT,                      -- added: profile field
            created_at     TEXT NOT NULL              -- added: registration time
        );

        -- EMPLOYEES: ERD columns + password_hash (added, for login).
        CREATE TABLE IF NOT EXISTS employees (
            employee_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name     TEXT NOT NULL,
            role          TEXT NOT NULL,              -- e.g. 'admin', 'credit_officer'
            login         TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL               -- added: login
        );

        -- EMPLOYMENT: one client can have many jobs (1-to-many).
        CREATE TABLE IF NOT EXISTS employment (
            employment_id  INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id      INTEGER NOT NULL,
            employer_name  TEXT NOT NULL,
            position       TEXT,
            monthly_income REAL NOT NULL,             -- KZT
            FOREIGN KEY (client_id) REFERENCES clients (client_id) ON DELETE CASCADE
        );

        -- DOCUMENTS: uploaded files (passport etc.). We store the path and a
        -- SHA-256 hash of the file content (to detect if the file was changed).
        CREATE TABLE IF NOT EXISTS documents (
            document_id INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id   INTEGER NOT NULL,
            doc_type    TEXT NOT NULL,                -- e.g. 'passport'
            file_path   TEXT NOT NULL,
            file_hash   TEXT NOT NULL,
            FOREIGN KEY (client_id) REFERENCES clients (client_id) ON DELETE CASCADE
        );

        -- LOAN_APPLICATIONS: employee_id is NULL until an employee reviews it.
        CREATE TABLE IF NOT EXISTS loan_applications (
            application_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id        INTEGER NOT NULL,
            employee_id      INTEGER,                 -- NULLABLE
            requested_amount REAL NOT NULL,           -- KZT
            term_months      INTEGER NOT NULL,
            purpose          TEXT,
            status           TEXT NOT NULL,           -- 'Approved' / 'Rejected' / 'Pending Admin Review'
            approval_type    TEXT NOT NULL,           -- 'Auto' / 'Manual'
            created_at       TEXT NOT NULL,
            FOREIGN KEY (client_id)   REFERENCES clients (client_id)     ON DELETE CASCADE,
            FOREIGN KEY (employee_id) REFERENCES employees (employee_id) ON DELETE SET NULL
        );

        -- CLIENT_CHECKS: results of automatic checks for each application.
        CREATE TABLE IF NOT EXISTS client_checks (
            check_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id INTEGER NOT NULL,
            check_type     TEXT NOT NULL,             -- IIN_FORMAT, AGE_18, INCOME_DTI, AMOUNT_LIMIT
            result_status  TEXT NOT NULL,             -- PASS / FAIL / MANUAL_REVIEW
            checked_at     TEXT NOT NULL,
            FOREIGN KEY (application_id) REFERENCES loan_applications (application_id) ON DELETE CASCADE
        );

        -- LOANS: application_id is UNIQUE -> one application becomes at most
        -- ONE loan (this is how a 1-to-1 relationship is made in SQL).
        CREATE TABLE IF NOT EXISTS loans (
            loan_id         INTEGER PRIMARY KEY AUTOINCREMENT,
            application_id  INTEGER NOT NULL UNIQUE,
            approved_amount REAL NOT NULL,
            interest_rate   REAL NOT NULL,            -- % per year
            issue_date      TEXT NOT NULL,
            FOREIGN KEY (application_id) REFERENCES loan_applications (application_id) ON DELETE CASCADE
        );

        -- REPAYMENTS: the monthly payment schedule of a loan.
        CREATE TABLE IF NOT EXISTS repayments (
            payment_id INTEGER PRIMARY KEY AUTOINCREMENT,
            loan_id    INTEGER NOT NULL,
            due_date   TEXT NOT NULL,
            amount_due REAL NOT NULL,
            status     TEXT NOT NULL DEFAULT 'Pending',  -- 'Pending' / 'Paid'
            FOREIGN KEY (loan_id) REFERENCES loans (loan_id) ON DELETE CASCADE
        );

        -- TELEGRAM (additive). Pairing codes are stored only as SHA-256 hashes.
        -- client_id UNIQUE and telegram_user_id UNIQUE => one client, one Telegram user.
        CREATE TABLE IF NOT EXISTS telegram_links (
            link_id          INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id        INTEGER NOT NULL UNIQUE,
            telegram_user_id INTEGER NOT NULL UNIQUE,
            linked_at        TEXT NOT NULL,
            FOREIGN KEY (client_id) REFERENCES clients (client_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS telegram_pairing_codes (
            code_id     INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id   INTEGER NOT NULL,
            code_hash   TEXT NOT NULL UNIQUE,
            created_at  TEXT NOT NULL,
            expires_at  TEXT NOT NULL,
            consumed_at TEXT,
            FOREIGN KEY (client_id) REFERENCES clients (client_id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS telegram_link_attempts (
            attempt_id       INTEGER PRIMARY KEY AUTOINCREMENT,
            telegram_user_id INTEGER NOT NULL,
            attempted_at     TEXT NOT NULL,
            success          INTEGER NOT NULL CHECK (success IN (0, 1))
        );

        CREATE INDEX IF NOT EXISTS idx_telegram_attempts_user_time
            ON telegram_link_attempts (telegram_user_id, attempted_at);
        CREATE INDEX IF NOT EXISTS idx_telegram_attempts_time
            ON telegram_link_attempts (attempted_at);
    """)

    # End-term tables (support, password reset). IF NOT EXISTS upgrades an old mfo.db.
    conn.executescript(SUPPORT_AND_RESET_SCHEMA)
    upgrade_support_topics(conn)
    # New column for an old mfo.db: ALTER TABLE only if it is missing.
    columns = [row["name"] for row in conn.execute("PRAGMA table_info(clients)")]
    if "password_changed_at" not in columns:
        conn.execute("ALTER TABLE clients ADD COLUMN password_changed_at INTEGER")
    # The language the client last used on the site (for automatic support replies); NULL = unknown.
    if "lang" not in columns:
        conn.execute("ALTER TABLE clients ADD COLUMN lang TEXT")
    # CLIENT_CHANGES: history of profile edits made by employees (PATCH /api/clients/{id}).
    # The values are stored MASKED for IIN / phone / e-mail (see app/services/client_edit.py).
    conn.execute("""
        CREATE TABLE IF NOT EXISTS client_changes (
            change_id   INTEGER PRIMARY KEY AUTOINCREMENT,
            client_id   INTEGER NOT NULL,
            field       TEXT NOT NULL,
            old_value   TEXT,
            new_value   TEXT,
            employee_id INTEGER,
            reason      TEXT NOT NULL,
            ticket_id   INTEGER,
            changed_at  TEXT NOT NULL,
            FOREIGN KEY (client_id)   REFERENCES clients (client_id)     ON DELETE CASCADE,
            FOREIGN KEY (employee_id) REFERENCES employees (employee_id) ON DELETE SET NULL
        )""")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_client_changes_client ON client_changes (client_id, changed_at)")

    # Create the default employee only if this login does not exist yet.
    # The "?" is a placeholder: sqlite3 safely inserts the value for us.
    # This protects against SQL injection (never build SQL with + or f-strings!).
    existing = conn.execute(
        "SELECT employee_id FROM employees WHERE login = ?", (ADMIN_LOGIN,)
    ).fetchone()  # fetchone() -> one row, or None
    if existing is None:
        conn.execute(
            "INSERT INTO employees (full_name, role, login, password_hash) VALUES (?, ?, ?, ?)",
            ("Credit Officer (Admin)", "admin", ADMIN_LOGIN, hash_password(ADMIN_PASSWORD)),
        )

    # commit() saves the changes to the file. Without it, nothing is saved.
    conn.commit()
    conn.close()


def upgrade_support_topics(conn):
    """An old mfo.db: its support_tickets CHECK does not know the topic 'personal_info' yet.
    SQLite cannot change a CHECK, so the table is rebuilt (the official 12-step way): a new table,
    copy the rows, drop the old one, rename. Foreign keys are OFF meanwhile, so the replies stay."""
    row = conn.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'support_tickets'").fetchone()
    if row is None or "personal_info" in row["sql"]:
        return
    start = SUPPORT_AND_RESET_SCHEMA.index("CREATE TABLE IF NOT EXISTS support_tickets")
    end = SUPPORT_AND_RESET_SCHEMA.index(");", start) + 2
    create_new = SUPPORT_AND_RESET_SCHEMA[start:end].replace("IF NOT EXISTS support_tickets", "support_tickets_new", 1)
    conn.commit()
    conn.execute("PRAGMA foreign_keys = OFF")
    try:
        conn.executescript(f"""
            BEGIN;
            {create_new}
            INSERT INTO support_tickets_new SELECT ticket_id, client_id, guest_name, guest_contact, topic, subject,
                   message, status, employee_id, created_at, updated_at FROM support_tickets;
            DROP TABLE support_tickets;
            ALTER TABLE support_tickets_new RENAME TO support_tickets;
            CREATE INDEX IF NOT EXISTS idx_support_tickets_status ON support_tickets (status, updated_at);
            COMMIT;
        """)
    finally:
        conn.execute("PRAGMA foreign_keys = ON")


def rows_to_dicts(rows):
    # sqlite3.Row -> normal dict, so FastAPI can turn it into JSON.
    return [dict(row) for row in rows]


# =============== CLIENTS ===============

# Columns we may show publicly (we never return password_hash!)
CLIENT_COLUMNS = "client_id, iin, full_name, birth_date, phone, address, email, marital_status, created_at"


def create_client(iin, full_name, birth_date, phone, address, email, password,
                  marital_status, created_at):
    conn = get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO clients (iin, full_name, birth_date, phone, address, email,
                                    password_hash, marital_status, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (iin, full_name, birth_date, phone, address, email,
             hash_password(password), marital_status, created_at),
        )
        conn.commit()
        return cursor.lastrowid  # lastrowid = the id SQLite just gave to the new row
    finally:
        # Also after a duplicate IIN/e-mail (IntegrityError): an unclosed connection keeps the
        # failed transaction open and can lock the database file for other requests.
        conn.close()


def get_clients():
    conn = get_connection()
    rows = conn.execute(f"SELECT {CLIENT_COLUMNS} FROM clients ORDER BY client_id").fetchall()
    conn.close()
    return rows_to_dicts(rows)


def get_client(client_id):
    conn = get_connection()
    row = conn.execute(f"SELECT {CLIENT_COLUMNS} FROM clients WHERE client_id = ?", (client_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def email_owner(email):
    """client_id that uses this e-mail (the login), or None."""
    conn = get_connection()
    row = conn.execute("SELECT client_id FROM clients WHERE email = ?", (email,)).fetchone()
    conn.close()
    return row["client_id"] if row else None


def update_client_contacts(client_id, phone=None, email=None):
    """/profile: only the phone and the e-mail may change (the rest goes through support)."""
    sets, params = [], []
    if phone is not None:
        sets.append("phone = ?")
        params.append(phone)
    if email is not None:
        sets.append("email = ?")
        params.append(email)
    if not sets:
        return 0
    conn = get_connection()
    try:
        cursor = conn.execute(f"UPDATE clients SET {', '.join(sets)} WHERE client_id = ?", (*params, client_id))
        conn.commit()
        return cursor.rowcount
    finally:
        conn.close()


# Columns an EMPLOYEE may change in the client card (PATCH /api/clients/{id}); never password_hash etc.
EDITABLE_CLIENT_COLUMNS = ("full_name", "birth_date", "address", "marital_status", "phone", "email", "iin")


def iin_owner(iin):
    """client_id that has this IIN, or None."""
    conn = get_connection()
    row = conn.execute("SELECT client_id FROM clients WHERE iin = ?", (iin,)).fetchone()
    conn.close()
    return row["client_id"] if row else None


def client_phones():
    """[(client_id, phone)] - to compare phone numbers by digits (any format)."""
    conn = get_connection()
    rows = conn.execute("SELECT client_id, phone FROM clients").fetchall()
    conn.close()
    return [(row["client_id"], row["phone"]) for row in rows]


def update_client_fields(client_id, changes, history, employee_id, reason, ticket_id, now):
    """Employee edit: UPDATE clients + one client_changes row per field, in ONE transaction.
    changes: {column: new value}; history: [(field, old masked, new masked)]."""
    bad = [column for column in changes if column not in EDITABLE_CLIENT_COLUMNS]
    if bad or not changes:
        raise ValueError("not editable: " + ",".join(bad))
    sets = ", ".join(column + " = ?" for column in changes)   # names come from the whitelist above
    conn = get_connection()
    try:
        conn.execute(f"UPDATE clients SET {sets} WHERE client_id = ?", (*changes.values(), client_id))
        conn.executemany(
            """INSERT INTO client_changes (client_id, field, old_value, new_value, employee_id, reason, ticket_id, changed_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            [(client_id, field, old, new, employee_id, reason, ticket_id, now) for field, old, new in history])
        conn.commit()
    finally:
        conn.close()


def list_client_changes(client_id, limit=100):
    conn = get_connection()
    rows = conn.execute(
        """SELECT h.change_id, h.field, h.old_value, h.new_value, h.employee_id, e.full_name AS employee_name,
                  h.reason, h.ticket_id, h.changed_at
           FROM client_changes h LEFT JOIN employees e ON e.employee_id = h.employee_id
           WHERE h.client_id = ? ORDER BY h.changed_at DESC, h.change_id DESC LIMIT ?""",
        (client_id, int(limit))).fetchall()
    conn.close()
    return rows_to_dicts(rows)


def last_client_change(client_id):
    """When an employee last changed this client's data ('YYYY-MM-DD HH:MM:SS'), or None."""
    conn = get_connection()
    row = conn.execute("SELECT MAX(changed_at) AS at FROM client_changes WHERE client_id = ?", (client_id,)).fetchone()
    conn.close()
    return row["at"] if row else None


def set_client_lang(client_id, lang):
    conn = get_connection()
    conn.execute("UPDATE clients SET lang = ? WHERE client_id = ?", (lang, client_id))
    conn.commit()
    conn.close()


def get_client_lang(client_id):
    conn = get_connection()
    row = conn.execute("SELECT lang FROM clients WHERE client_id = ?", (client_id,)).fetchone()
    conn.close()
    return row["lang"] if row else None


def get_client_login(email):
    # Used only for login: here we DO need password_hash.
    conn = get_connection()
    row = conn.execute("SELECT client_id, password_hash FROM clients WHERE email = ?", (email,)).fetchone()
    conn.close()
    return row


def find_client_id(identifier):
    """Password reset: the client_id for an e-mail, a phone or an IIN, or None.
    Phone numbers are compared by their last 10 digits (+7 701 123 45 67 == 87011234567)."""
    text = str(identifier or "").strip()
    if not text or len(text) > 120:
        return None
    conn = get_connection()
    try:
        if "@" in text:
            row = conn.execute("SELECT client_id FROM clients WHERE email = ?", (text.lower(),)).fetchone()
            return row["client_id"] if row else None
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) == 12 and text.isdigit():
            row = conn.execute("SELECT client_id FROM clients WHERE iin = ?", (digits,)).fetchone()
            if row:
                return row["client_id"]
        if len(digits) >= 10:
            for row in conn.execute("SELECT client_id, phone FROM clients WHERE phone IS NOT NULL"):
                stored = "".join(ch for ch in str(row["phone"]) if ch.isdigit())
                if len(stored) >= 10 and stored[-10:] == digits[-10:]:
                    return row["client_id"]
        return None
    finally:
        conn.close()


def set_client_password(client_id, password, changed_at):
    """New password (hashed) + the time of the change: login tokens issued before it stop working."""
    conn = get_connection()
    cursor = conn.execute("UPDATE clients SET password_hash = ?, password_changed_at = ? WHERE client_id = ?",
                          (hash_password(password), int(changed_at), client_id))
    conn.commit()
    conn.close()
    return cursor.rowcount == 1


def get_password_changed_at(client_id):
    """Unix time of the last password reset, or None (never reset / no such client)."""
    conn = get_connection()
    row = conn.execute("SELECT password_changed_at FROM clients WHERE client_id = ?", (client_id,)).fetchone()
    conn.close()
    return row["password_changed_at"] if row else None


def delete_client(client_id):
    # Thanks to ON DELETE CASCADE, SQLite also deletes the client's employment,
    # documents, applications, their checks, loans and repayments.
    conn = get_connection()
    cursor = conn.execute("DELETE FROM clients WHERE client_id = ?", (client_id,))
    conn.commit()
    deleted = cursor.rowcount  # how many rows were deleted (0 or 1)
    conn.close()
    return deleted


def get_total_income(client_id):
    # SUM() adds up monthly_income of ALL jobs of this client.
    # COALESCE(x, 0) returns 0 when the client has no jobs (SUM gives NULL then).
    conn = get_connection()
    row = conn.execute(
        "SELECT COALESCE(SUM(monthly_income), 0) AS total FROM employment WHERE client_id = ?",
        (client_id,),
    ).fetchone()
    conn.close()
    return row["total"]


# =============== EMPLOYEES ===============

def get_employees():
    conn = get_connection()
    rows = conn.execute("SELECT employee_id, full_name, role, login FROM employees").fetchall()
    conn.close()
    return rows_to_dicts(rows)


def get_employee(employee_id):
    conn = get_connection()
    row = conn.execute(
        "SELECT employee_id, full_name, role, login FROM employees WHERE employee_id = ?", (employee_id,)
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_employee_login(login):
    conn = get_connection()
    row = conn.execute("SELECT employee_id, password_hash FROM employees WHERE login = ?", (login,)).fetchone()
    conn.close()
    return row


# =============== EMPLOYMENT ===============

def create_employment(client_id, employer_name, position, monthly_income):
    # If client_id does not exist, SQLite raises sqlite3.IntegrityError
    # ("FOREIGN KEY constraint failed"). main.py catches it.
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO employment (client_id, employer_name, position, monthly_income) VALUES (?, ?, ?, ?)",
            (client_id, employer_name, position, monthly_income),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()  # "finally" runs even if there was an error


def get_employment(client_id):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM employment WHERE client_id = ?", (client_id,)).fetchall()
    conn.close()
    return rows_to_dicts(rows)


# =============== DOCUMENTS ===============

def create_document(client_id, doc_type, file_path, file_hash):
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO documents (client_id, doc_type, file_path, file_hash) VALUES (?, ?, ?, ?)",
            (client_id, doc_type, file_path, file_hash),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_documents(client_id):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM documents WHERE client_id = ?", (client_id,)).fetchall()
    conn.close()
    return rows_to_dicts(rows)


# =============== LOAN APPLICATIONS ===============

def create_application(client_id, requested_amount, term_months, purpose, status,
                       approval_type, created_at):
    conn = get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO loan_applications (client_id, requested_amount, term_months, purpose,
                                              status, approval_type, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (client_id, requested_amount, term_months, purpose, status, approval_type, created_at),
        )
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


# JOIN connects tables: for every application we also take the client's data,
# the total income (a small sub-query) and the reviewer's name.
# LEFT JOIN keeps the application even when employee_id is NULL (not reviewed yet).
APPLICATION_SELECT = """
    SELECT a.*, c.full_name, c.iin,
           (SELECT COALESCE(SUM(e.monthly_income), 0) FROM employment e
             WHERE e.client_id = a.client_id) AS monthly_income,
           emp.full_name AS reviewed_by
    FROM loan_applications a
    JOIN clients c        ON c.client_id = a.client_id
    LEFT JOIN employees emp ON emp.employee_id = a.employee_id
"""


def get_applications(client_id=None):
    conn = get_connection()
    # The if-condition decides whether we filter by client or return everything.
    if client_id is None:
        rows = conn.execute(APPLICATION_SELECT + " ORDER BY a.application_id DESC").fetchall()
    else:
        rows = conn.execute(
            APPLICATION_SELECT + " WHERE a.client_id = ? ORDER BY a.application_id DESC", (client_id,)
        ).fetchall()
    conn.close()
    return rows_to_dicts(rows)


def get_application(application_id):
    conn = get_connection()
    row = conn.execute(APPLICATION_SELECT + " WHERE a.application_id = ?", (application_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def set_application_decision(application_id, status, employee_id):
    # UPDATE changes an existing row. WHERE says which row.
    conn = get_connection()
    conn.execute(
        "UPDATE loan_applications SET status = ?, employee_id = ? WHERE application_id = ?",
        (status, employee_id, application_id),
    )
    conn.commit()
    conn.close()


# =============== CLIENT CHECKS ===============

def create_checks(application_id, checks, checked_at):
    # checks is a list of pairs like [("IIN_FORMAT", "PASS"), ("AGE_18", "PASS")]
    conn = get_connection()
    for check_type, result_status in checks:
        conn.execute(
            "INSERT INTO client_checks (application_id, check_type, result_status, checked_at) VALUES (?, ?, ?, ?)",
            (application_id, check_type, result_status, checked_at),
        )
    conn.commit()
    conn.close()


def get_checks(application_id):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM client_checks WHERE application_id = ? ORDER BY check_id", (application_id,)
    ).fetchall()
    conn.close()
    return rows_to_dicts(rows)


# =============== LOANS + REPAYMENTS ===============

def create_loan_with_schedule(application_id, approved_amount, interest_rate, issue_date, schedule):
    # A loan and its schedule are saved in ONE transaction:
    # either everything is saved (commit) or nothing (rollback).
    # schedule = list of (due_date, amount_due)
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO loans (application_id, approved_amount, interest_rate, issue_date) VALUES (?, ?, ?, ?)",
            (application_id, approved_amount, interest_rate, issue_date),
        )
        loan_id = cursor.lastrowid
        for due_date, amount_due in schedule:
            conn.execute(
                "INSERT INTO repayments (loan_id, due_date, amount_due, status) VALUES (?, ?, ?, 'Pending')",
                (loan_id, due_date, amount_due),
            )
        conn.commit()
        return loan_id
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


LOAN_SELECT = """
    SELECT l.*, a.client_id, a.term_months, c.full_name,
           (SELECT COUNT(*) FROM repayments r WHERE r.loan_id = l.loan_id AND r.status = 'Paid') AS paid_count,
           (SELECT COUNT(*) FROM repayments r WHERE r.loan_id = l.loan_id) AS payments_count
    FROM loans l
    JOIN loan_applications a ON a.application_id = l.application_id
    JOIN clients c ON c.client_id = a.client_id
"""


def get_loans(client_id=None):
    conn = get_connection()
    if client_id is None:
        rows = conn.execute(LOAN_SELECT + " ORDER BY l.loan_id DESC").fetchall()
    else:
        rows = conn.execute(LOAN_SELECT + " WHERE a.client_id = ? ORDER BY l.loan_id DESC", (client_id,)).fetchall()
    conn.close()
    return rows_to_dicts(rows)


def get_loan(loan_id):
    conn = get_connection()
    row = conn.execute(LOAN_SELECT + " WHERE l.loan_id = ?", (loan_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def get_repayments(loan_id):
    conn = get_connection()
    rows = conn.execute("SELECT * FROM repayments WHERE loan_id = ? ORDER BY due_date, payment_id", (loan_id,)).fetchall()
    conn.close()
    return rows_to_dicts(rows)


def get_repayment(payment_id):
    conn = get_connection()
    row = conn.execute("SELECT * FROM repayments WHERE payment_id = ?", (payment_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def mark_repayment_paid(payment_id):
    conn = get_connection()
    conn.execute("UPDATE repayments SET status = 'Paid' WHERE payment_id = ?", (payment_id,))
    conn.commit()
    conn.close()
