# tests/test_brand.py
# Brand Tulpar (docs/FRONTEND.md "Бренд: Tulpar"): logo files, favicon, bot avatar 512x512,
# the name and the tagline in all 4 languages, the bot greeting.
import os
import struct

from app.web import i18n

STATIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "web", "static")


def test_brand_files_exist_and_avatar_is_square_512():
    for name in ("brand/tulpar-mark.svg", "brand/tulpar-wordmark.svg", "brand/tulpar-avatar.svg", "favicon.svg"):
        text = open(os.path.join(STATIC, name), encoding="utf-8").read()
        assert text.lstrip().startswith("<svg") and "#14B8C4" in text and "#D4A43A" in text, name
    with open(os.path.join(STATIC, "brand", "tulpar-avatar-512.png"), "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n" and struct.unpack(">II", head[16:24]) == (512, 512)


def test_name_and_tagline_in_every_language():
    for language in i18n.LANGUAGES:
        assert i18n.translate(language, "app.name") == "Tulpar"
        assert i18n.translate(language, "app.tagline") != "app.tagline"
        assert "Tulpar" in i18n.translate(language, "app.footer")
    assert i18n.translate("ru", "app.tagline") == "Деньги за минуту"


def test_pages_show_logo_wordmark_and_favicon(client):
    page = client.get("/login").text
    assert '/static/brand/tulpar-mark.svg' in page and 'href="/static/favicon.svg"' in page
    assert 'class="wordmark-tul">TUL<' in page and 'class="wordmark-par">PAR<' in page
    assert "Деньги за минуту" in page
    for path in ("/static/favicon.svg", "/static/brand/tulpar-avatar-512.png"):
        assert client.get(path).status_code == 200


def test_bot_greets_with_the_brand():
    from bot import texts
    assert "Tulpar" in texts.START_TEXT and "Tulpar" in texts.HELP_TEXT
