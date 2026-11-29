# app/web/templates.py
# One Jinja2 environment for every HTML page (pages.py, the face page, error pages).
# The folder is found from the project folder, so the app works from any current directory.
from fastapi.templating import Jinja2Templates

from app.core import config
from app.web import i18n

templates = Jinja2Templates(directory=config.TEMPLATES_DIR)
# The camera template (_face_camera.html) mirrors the preview only if the camera itself does not.
templates.env.globals["face_camera_mirrored"] = config.face.CAMERA_MIRRORED
# Support contacts for the footer and the support pages (app/core/config.py; the phone is a demo number).
templates.env.globals["contacts"] = {"email": config.SUPPORT_EMAIL, "phone": config.SUPPORT_PHONE,
                                     "phone_tel": config.SUPPORT_PHONE_TEL}

# Languages (app/web/i18n.py): {{ t("key") }}, {{ lang() }}, {{ html_lang() }}, {{ i18n_texts()|tojson }}.
templates.env.globals["t"] = i18n.t
templates.env.globals["lang"] = i18n.current_language
templates.env.globals["html_lang"] = i18n.html_language
templates.env.globals["i18n_texts"] = i18n.texts_for_js
templates.env.globals["languages"] = i18n.LANGUAGES
# |tojson keeps Cyrillic/Kazakh letters as they are (smaller pages, readable source).
# It still escapes < > & ' so the JSON cannot break out of the <script> tag.
templates.env.policies["json.dumps_kwargs"] = {"sort_keys": True, "ensure_ascii": False}


def money(amount):
    """312450.5 -> "312 450,5 ₸" - the same format as money() in static/app.js (ru-RU, up to 2 digits)."""
    try:
        value = round(float(amount), 2)
    except (TypeError, ValueError):
        return "—"
    whole, _, cents = f"{value:,.2f}".partition(".")
    cents = cents.rstrip("0")
    text = whole.replace(",", " ") + ("," + cents if cents else "")
    return text + " ₸"


templates.env.filters["money"] = money
