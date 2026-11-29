# tests/test_brand.py
# Brand Tulpar (docs/FRONTEND.md "Бренд: Tulpar"): logo files, favicon, bot avatar 512x512,
# the name and the tagline in all 4 languages, the bot greeting.
import os
import struct

from app.web import i18n

STATIC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app", "web", "static")


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    assert head[:8] == b"\x89PNG\r\n\x1a\n", path
    return struct.unpack(">II", head[16:24])


def test_brand_files_are_the_original_logo_as_png():
    sizes = {name: png_size(os.path.join(STATIC, name)) for name in (
        "brand/tulpar-mark.png", "brand/tulpar-mark-160.png", "brand/tulpar-logo.png",
        "brand/tulpar-avatar-512.png", "favicon-32.png", "apple-touch-icon.png")}
    assert sizes["brand/tulpar-avatar-512.png"] == (512, 512)        # Telegram bot avatar, 1:1
    assert sizes["favicon-32.png"] == (32, 32) and sizes["apple-touch-icon.png"] == (180, 180)
    assert sizes["brand/tulpar-mark.png"][0] == 512
    assert os.path.exists(os.path.join(STATIC, "brand", "tulpar-logo-raster.jpg"))
    for old in ("brand/tulpar-mark.svg", "brand/tulpar-wordmark.svg", "brand/tulpar-avatar.svg", "favicon.svg"):
        assert not os.path.exists(os.path.join(STATIC, old)), old       # the hand-drawn SVG mark is gone
    for name in sizes:                                                 # small enough for the web
        assert os.path.getsize(os.path.join(STATIC, name)) < 100_000, name


def test_name_and_tagline_in_every_language():
    for language in i18n.LANGUAGES:
        assert i18n.translate(language, "app.name") == "Tulpar"
        assert i18n.translate(language, "app.tagline") != "app.tagline"
        assert "Tulpar" in i18n.translate(language, "app.footer")
    assert i18n.translate("ru", "app.tagline") == "Деньги за минуту"


def test_pages_show_logo_wordmark_and_favicon(client):
    page = client.get("/login").text
    assert '/static/brand/tulpar-mark-160.png' in page and 'href="/static/favicon-32.png"' in page
    assert 'href="/static/apple-touch-icon.png"' in page and ".svg" not in page
    assert 'class="wordmark-tul">TUL<' in page and 'class="wordmark-par">PAR<' in page
    assert "Деньги за минуту" in page
    for path in ("/static/favicon-32.png", "/static/apple-touch-icon.png", "/static/brand/tulpar-avatar-512.png",
                 "/static/brand/tulpar-logo.png", "/static/brand/tulpar-mark.png"):
        assert client.get(path).status_code == 200


def test_bot_greets_with_the_brand():
    from bot import texts
    assert "Tulpar" in texts.START_TEXT and "Tulpar" in texts.HELP_TEXT
