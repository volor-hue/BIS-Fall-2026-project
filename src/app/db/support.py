# app/db/support.py
# ------------------------------------------------------------
# SQL of the support tickets (tables support_tickets + support_replies, created in database.init_db).
# The rules (who may do what, text checks, notifications) are in app/services/support.py.
# ------------------------------------------------------------
from app.db.database import get_connection, rows_to_dicts

TICKET_SELECT = """
    SELECT t.*, c.full_name AS client_name, e.full_name AS employee_name,
           (SELECT COUNT(*) FROM support_replies r WHERE r.ticket_id = t.ticket_id) AS replies_count
    FROM support_tickets t
    LEFT JOIN clients c   ON c.client_id = t.client_id
    LEFT JOIN employees e ON e.employee_id = t.employee_id
"""


def create_ticket(client_id, guest_name, guest_contact, topic, subject, message, now):
    conn = get_connection()
    try:
        cursor = conn.execute(
            """INSERT INTO support_tickets (client_id, guest_name, guest_contact, topic, subject, message,
                                            status, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, 'new', ?, ?)""",
            (client_id, guest_name, guest_contact, topic, subject, message, now, now))
        conn.commit()
        return cursor.lastrowid
    finally:
        conn.close()


def get_ticket(ticket_id):
    conn = get_connection()
    row = conn.execute(TICKET_SELECT + " WHERE t.ticket_id = ?", (ticket_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def list_tickets(client_id=None, status=None, limit=200, topic=None):
    """client_id: only this client's tickets (None = all, for employees). status / topic: filter or None."""
    where, params = [], []
    if topic:
        where.append("t.topic = ?")
        params.append(topic)
    if client_id is not None:
        where.append("t.client_id = ?")
        params.append(client_id)
    if status:
        where.append("t.status = ?")
        params.append(status)
    sql = TICKET_SELECT + (" WHERE " + " AND ".join(where) if where else "")
    # Open tickets first (new, then in progress), the newest activity on top.
    sql += """ ORDER BY CASE t.status WHEN 'new' THEN 0 WHEN 'in_progress' THEN 1 ELSE 2 END,
               t.updated_at DESC, t.ticket_id DESC LIMIT ?"""
    params.append(int(limit))
    conn = get_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows_to_dicts(rows)


def add_reply(ticket_id, author_role, employee_id, message, now, new_status=None):
    """Save a reply and touch the ticket (updated_at, optionally status + employee) in ONE transaction."""
    conn = get_connection()
    try:
        cursor = conn.execute(
            "INSERT INTO support_replies (ticket_id, author_role, employee_id, message, created_at) VALUES (?, ?, ?, ?, ?)",
            (ticket_id, author_role, employee_id, message, now))
        if new_status:
            conn.execute("UPDATE support_tickets SET status = ?, employee_id = COALESCE(?, employee_id), updated_at = ? "
                         "WHERE ticket_id = ?", (new_status, employee_id, now, ticket_id))
        else:
            conn.execute("UPDATE support_tickets SET updated_at = ? WHERE ticket_id = ?", (now, ticket_id))
        conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def list_replies(ticket_id):
    conn = get_connection()
    rows = conn.execute(
        """SELECT r.reply_id, r.ticket_id, r.author_role, r.message, r.created_at, e.full_name AS employee_name
           FROM support_replies r LEFT JOIN employees e ON e.employee_id = r.employee_id
           WHERE r.ticket_id = ? ORDER BY r.reply_id""", (ticket_id,)).fetchall()
    conn.close()
    return rows_to_dicts(rows)


def set_status(ticket_id, status, employee_id, now):
    conn = get_connection()
    cursor = conn.execute("UPDATE support_tickets SET status = ?, employee_id = ?, updated_at = ? WHERE ticket_id = ?",
                          (status, employee_id, now, ticket_id))
    conn.commit()
    conn.close()
    return cursor.rowcount == 1


def set_status_by_client(ticket_id, status, now):
    """The client closes or reopens their own ticket: the employee who took it stays."""
    conn = get_connection()
    cursor = conn.execute("UPDATE support_tickets SET status = ?, updated_at = ? WHERE ticket_id = ?",
                          (status, now, ticket_id))
    conn.commit()
    conn.close()
    return cursor.rowcount == 1


def count_by_status():
    conn = get_connection()
    rows = conn.execute("SELECT status, COUNT(*) AS n FROM support_tickets GROUP BY status").fetchall()
    conn.close()
    counts = {"new": 0, "in_progress": 0, "closed": 0}
    counts.update({row["status"]: row["n"] for row in rows})
    return counts
