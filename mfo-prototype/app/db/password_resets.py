# app/db/password_resets.py
# ------------------------------------------------------------
# SQL of "forgot password" by face (table password_resets, created in database.init_db).
#   start   -> reset_id (random, only its SHA-256 is stored), status 'started', expires in N minutes
#   face OK -> status 'verified' + a one-time reset_token (only its SHA-256 is stored)
#   new password saved -> status 'done' (the token cannot be used again)
# Every UPDATE repeats the expected status, so two requests at once cannot both win.
# The rules are in app/services/password_reset.py.
# ------------------------------------------------------------
import hashlib
from datetime import datetime, timedelta, timezone

from app.db.database import get_connection


def sha256(value):
    return hashlib.sha256(str(value or "").encode("utf-8")).hexdigest()


def _utc(moment):
    return moment.strftime("%Y-%m-%dT%H:%M:%S")


def _now():
    return datetime.now(timezone.utc)


def create(reset_id, client_id, minutes):
    now = _now()
    conn = get_connection()
    # Housekeeping: rows older than a day are useless (the abuse limit below looks at the last hour).
    conn.execute("DELETE FROM password_resets WHERE created_at < ?", (_utc(now - timedelta(days=1)),))
    conn.execute("""INSERT INTO password_resets (reset_hash, client_id, status, attempts, expires_at, created_at)
                    VALUES (?, ?, 'started', 0, ?, ?)""",
                 (sha256(reset_id), client_id, _utc(now + timedelta(minutes=minutes)), _utc(now)))
    conn.commit()
    conn.close()


def take_attempt(reset_id, max_attempts):
    """Count one face attempt. Returns {"row_id", "client_id", "attempts"}, or None for an unknown/expired
    reset, or {"too_many": True} when the attempts are used up."""
    now = _utc(_now())
    conn = get_connection()
    try:
        row = conn.execute("""SELECT reset_row_id, client_id, attempts FROM password_resets
                              WHERE reset_hash = ? AND status = 'started' AND expires_at > ?""",
                           (sha256(reset_id), now)).fetchone()
        if row is None:
            return None
        if row["attempts"] >= max_attempts:
            return {"too_many": True}
        conn.execute("UPDATE password_resets SET attempts = attempts + 1 WHERE reset_row_id = ?", (row["reset_row_id"],))
        conn.commit()
        return {"row_id": row["reset_row_id"], "client_id": row["client_id"], "attempts": row["attempts"] + 1}
    finally:
        conn.close()


def mark_verified(reset_id, token, minutes):
    """The face check passed: store the one-time reset_token (only for a 'started' reset of a real client)."""
    now = _now()
    conn = get_connection()
    cursor = conn.execute("""UPDATE password_resets SET status = 'verified', token_hash = ?, expires_at = ?
                             WHERE reset_hash = ? AND status = 'started' AND client_id IS NOT NULL
                               AND expires_at > ?""",
                          (sha256(token), _utc(now + timedelta(minutes=minutes)), sha256(reset_id), _utc(now)))
    conn.commit()
    conn.close()
    return cursor.rowcount == 1


def use_token(token):
    """Use up a reset_token -> client_id, or None (unknown, expired or already used)."""
    now = _utc(_now())
    conn = get_connection()
    try:
        row = conn.execute("""SELECT reset_row_id, client_id FROM password_resets
                              WHERE token_hash = ? AND status = 'verified' AND expires_at > ?""",
                           (sha256(token), now)).fetchone()
        if row is None:
            return None
        cursor = conn.execute("UPDATE password_resets SET status = 'done' WHERE reset_row_id = ? AND status = 'verified'",
                              (row["reset_row_id"],))
        conn.commit()
        return row["client_id"] if cursor.rowcount == 1 else None
    finally:
        conn.close()


def recent_count(client_id, minutes):
    """How many resets were started for this client in the last `minutes` (abuse limit)."""
    since = _utc(_now() - timedelta(minutes=minutes))
    conn = get_connection()
    row = conn.execute("SELECT COUNT(*) AS n FROM password_resets WHERE client_id = ? AND created_at > ?",
                       (client_id, since)).fetchone()
    conn.close()
    return row["n"]


def started_client(reset_id):
    """client_id of a started, not expired reset (does NOT count an attempt), or None."""
    now = _utc(_now())
    conn = get_connection()
    row = conn.execute("""SELECT client_id FROM password_resets
                          WHERE reset_hash = ? AND status = 'started' AND expires_at > ?""",
                       (sha256(reset_id), now)).fetchone()
    conn.close()
    return row["client_id"] if row else None
