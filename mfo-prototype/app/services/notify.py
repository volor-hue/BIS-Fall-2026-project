# app/services/notify.py
# ------------------------------------------------------------
# Optional Telegram notification to the staff: "a new support ticket came in".
# Uses the SAME settings as the bot (TELEGRAM_BOT_TOKEN + MFO_TELEGRAM_STAFF_IDS, app/core/config.py)
# and the public Telegram Bot API (sendMessage) with the standard library only.
#
# It does nothing (returns False) when the token is empty / the placeholder from .env.example,
# when there are no staff ids, or when MFO_SUPPORT_TELEGRAM_NOTIFY=0.
# It runs in a background thread, so a slow or broken internet never slows down the website.
# The message has only the ticket number and topic: no names, contacts, IIN or message text.
# ------------------------------------------------------------
import json
import logging
import re
import threading
import urllib.request

from app.core import config

log = logging.getLogger("mfo.web")
TOKEN_RE = re.compile(r"^[0-9]{5,15}:[A-Za-z0-9_-]{30,}$")


def _enabled():
    return config.get("MFO_SUPPORT_TELEGRAM_NOTIFY", "1").strip() not in ("0", "false", "no", "off")


def _send(token, chat_id, text):
    data = json.dumps({"chat_id": chat_id, "text": text}).encode("utf-8")
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage", data=data,
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=10):
        pass


def _send_all(token, chat_ids, text):
    for chat_id in chat_ids:
        try:
            _send(token, chat_id, text)
        except Exception as error:   # noqa: BLE001 - a notification must never break anything
            log.warning("support notify failed: %s", type(error).__name__)


def notify_staff(text, background=True):
    """Send `text` to every staff Telegram id. Returns True if a sending was started."""
    token = config.telegram_token_raw()
    staff = config.parse_staff_ids(config.telegram_staff_ids_raw()) or frozenset()
    if not _enabled() or not TOKEN_RE.match(token or "") or not staff:
        return False
    ids = sorted(staff)
    if background:
        threading.Thread(target=_send_all, args=(token, ids, text), daemon=True).start()
    else:
        _send_all(token, ids, text)
    return True
