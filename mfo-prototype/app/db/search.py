# app/db/search.py
# ------------------------------------------------------------
# ONE search used by the employee panel (/admin, GET /api/clients?q=, GET /api/search?q=)
# and by the Telegram bot command /find (bot/service.py), so both find the same clients.
#
# Why the matching is done in Python and not with SQL LIKE / LOWER():
#   SQLite's LOWER() and LIKE are case-insensitive only for Latin letters. "НУРБЕК" would not
#   find "Нурбек", and Kazakh letters (Ә, Қ, Ү ...) would not work at all. str.casefold() knows
#   every alphabet. "ё" is treated as "е" (people type both). A prototype has hundreds of clients,
#   so reading them is cheap; a big system would use a full-text index instead.
#
# What can be searched (employees only, checked in app/api/):
#   full name (part, any case), client ID (#12 or 12), full IIN (12 digits), phone (any format,
#   by digits), e-mail (part). The IIN is masked in the answers: 9901******56.
# The bot only searches by name (it never accepts IIN/phone/e-mail, see bot/service.py).
# ------------------------------------------------------------
from app.db.database import get_connection

MAX_QUERY = 80


def fold(text):
    """Text for comparing: case-insensitive, single spaces, ё = е."""
    return " ".join(str(text or "").casefold().replace("ё", "е").split())


def digits_of(text):
    return "".join(ch for ch in str(text or "") if ch.isdigit())


def mask_iin(iin):
    """'990101300456' -> '9901******56' (birth year/month stay visible, the rest is hidden)."""
    iin = str(iin or "")
    if len(iin) != 12:
        return "*" * len(iin)
    return iin[:4] + "*" * 6 + iin[-2:]


def clients_by_name(folded_query):
    """[(client_id, full_name)] whose folded name contains folded_query (already folded by the caller)."""
    conn = get_connection()
    try:
        rows = conn.execute("SELECT client_id, full_name FROM clients ORDER BY client_id").fetchall()
    finally:
        conn.close()
    return [(row["client_id"], row["full_name"]) for row in rows if folded_query in fold(row["full_name"])]


def _client_matches(row, folded, digits, number):
    """Which field matched, or None."""
    if number is not None and row["client_id"] == number:
        return "client_id"
    if folded and folded in fold(row["full_name"]):
        return "full_name"
    if len(digits) == 12 and row["iin"] == digits:
        return "iin"
    phone = digits_of(row["phone"])
    if len(digits) >= 5 and phone and (digits in phone or (len(digits) >= 10 and phone[-10:] == digits[-10:])):
        return "phone"
    if ("@" in folded or len(folded) >= 3) and folded in fold(row["email"]):
        return "email"
    return None


def _parse(query):
    text = str(query or "").strip()[:MAX_QUERY]
    folded = fold(text)
    digits = digits_of(text)
    bare = text.lstrip("#").strip()
    number = int(bare) if bare.isdigit() and len(bare) <= 9 else None
    return folded, digits, number


def search_clients(query, limit=50):
    """Clients for the employee panel. Each item has a masked IIN and "matched_by"."""
    folded, digits, number = _parse(query)
    if not folded:
        return []
    conn = get_connection()
    try:
        rows = conn.execute(
            """SELECT c.client_id, c.iin, c.full_name, c.phone, c.email, c.birth_date, c.created_at,
                      (SELECT COUNT(*) FROM loan_applications a WHERE a.client_id = c.client_id) AS applications,
                      (SELECT COUNT(*) FROM loans l JOIN loan_applications a ON a.application_id = l.application_id
                        WHERE a.client_id = c.client_id) AS loans
               FROM clients c ORDER BY c.client_id""").fetchall()
        enrolled = {row[0] for row in conn.execute(
            "SELECT DISTINCT client_id FROM face_references")} if _has_table(conn, "face_references") else set()
    finally:
        conn.close()
    found = []
    for row in rows:
        field = _client_matches(row, folded, digits, number)
        if field is None:
            continue
        item = dict(row)
        item["iin_masked"] = mask_iin(item.pop("iin"))
        item["matched_by"] = field
        item["has_biometrics"] = item["client_id"] in enrolled
        found.append(item)
        if len(found) >= limit:
            break
    return found


def search_applications_and_loans(query, limit=50):
    """Applications and loans by their number, the client's name / ID / IIN, purpose or status."""
    folded, digits, number = _parse(query)
    if not folded:
        return {"applications": [], "loans": []}
    conn = get_connection()
    try:
        apps = conn.execute(
            """SELECT a.application_id, a.client_id, a.requested_amount, a.term_months, a.purpose, a.status,
                      a.approval_type, a.created_at, c.full_name, c.iin, l.loan_id, l.approved_amount
               FROM loan_applications a JOIN clients c ON c.client_id = a.client_id
               LEFT JOIN loans l ON l.application_id = a.application_id
               ORDER BY a.application_id DESC""").fetchall()
    finally:
        conn.close()
    applications, loans = [], []
    for row in apps:
        hit = (number is not None and number in (row["application_id"], row["client_id"], row["loan_id"])) \
            or folded in fold(row["full_name"]) or (len(digits) == 12 and row["iin"] == digits) \
            or (len(folded) >= 3 and (folded in fold(row["purpose"]) or folded in fold(row["status"])))
        if not hit:
            continue
        item = dict(row)
        item["iin_masked"] = mask_iin(item.pop("iin"))
        if len(applications) < limit:
            applications.append(item)
        if item["loan_id"] is not None and len(loans) < limit:
            loans.append({"loan_id": item["loan_id"], "application_id": item["application_id"],
                          "client_id": item["client_id"], "full_name": item["full_name"],
                          "approved_amount": item["approved_amount"]})
    return {"applications": applications, "loans": loans}


def _has_table(conn, name):
    return conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)).fetchone() is not None
