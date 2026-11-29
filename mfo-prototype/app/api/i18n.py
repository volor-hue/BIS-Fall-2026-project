# app/api/i18n.py
# ------------------------------------------------------------
#   GET /api/i18n?lang=ru|kk|en|zh   public: all interface texts of one language (for the frontend / mobile).
#   Without ?lang: the language of the request (cookie "lang", Accept-Language, default ru).
#   The texts themselves live in app/web/locales/*.json (see app/web/i18n.py).
# ------------------------------------------------------------
from typing import Optional

from fastapi import APIRouter, Query, Request

from app.web import i18n

router = APIRouter(tags=["i18n"])


@router.get("/api/i18n")
def api_i18n(request: Request, lang: Optional[str] = Query(None, max_length=10)):
    chosen = lang if lang in i18n.LANGUAGES else i18n.language_of(request)
    return {"lang": chosen, "languages": list(i18n.LANGUAGES), "default": i18n.DEFAULT_LANGUAGE,
            "messages": i18n.dictionary(chosen)}
