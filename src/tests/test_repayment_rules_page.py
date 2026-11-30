# tests/test_repayment_rules_page.py
# The "Repayment rules" block of the client dashboard (dashboard.html, #repayment-rules):
# it explains BR-1...BR-5 in plain words, and its numbers come from app/repayment_rules/rules.py.
import pytest

from app.repayment_rules import rules
from app.web import i18n, templates

CLIENT = {"iin": "900101300777", "full_name": "Rules Client", "birth_date": "1990-01-01",
          "phone": "+77010000077", "email": "rules@test.kz", "password": "rules12345", "address": "Almaty",
          "employer_name": "Halyk", "position": "Dev", "monthly_income": 300000}


@pytest.fixture
def client_user(client, as_user):
    assert client.post("/api/auth/register", json=CLIENT).status_code == 201
    return as_user(CLIENT["email"], CLIENT["password"])


def test_numbers_come_from_the_rules():
    info = templates.repayment_rules_info()
    assert info["rate"] == f"{rules.PENALTY_RATE_PER_DAY * 100:g}" == "0.5"
    assert info["cap"] == f"{rules.PENALTY_CAP_SHARE * 100:g}" == "50"
    # 10 000 ₸, 10 days late: 10 000 * 0.5% * 10 = 500 ₸ -> 10 500 ₸ to pay.
    # money() puts a non-breaking space before ₸ and between thousands, so compare with money() itself.
    assert rules.penalty_for(10000, 10) == 500
    assert info["example_penalty"] == templates.money(500)
    assert info["example_total"] == templates.money(10500)


def test_dashboard_shows_the_rules_in_russian(client_user):
    page = client_user.get("/dashboard").text
    texts = i18n.TEXTS["ru"]
    assert 'id="repayment-rules"' in page and texts["rules.title"] in page
    assert "пеня 0,5% от суммы платежа" in page and "не больше 50%" in page   # decimal comma in Russian
    assert "«Просрочен»" in page                                               # the same word as the status chip
    assert templates.money(500) in page and templates.money(10500) in page


@pytest.mark.parametrize("language", i18n.LANGUAGES)
def test_rules_block_speaks_every_language(client_user, language):
    client_user.cookies.set("lang", language)
    page = client_user.get("/dashboard").text
    texts = i18n.TEXTS[language]
    for key in ("rules.title", "rules.pay_overdue", "rules.payoff", "rules.payoff_blocked"):
        assert texts[key] in page, (language, key)
    assert texts["status.Overdue"] in page
    rate = "0.5" if language in ("en", "zh") else "0,5"
    assert rate + "%" in page, language
