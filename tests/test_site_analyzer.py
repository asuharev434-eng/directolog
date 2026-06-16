from __future__ import annotations

from directolog.services.site_analyzer import SiteAnalyzer


def test_site_analyzer_extracts_core_signals() -> None:
    html = """
    <html>
      <head><title>Ремонт окон в Москве</title></head>
      <body>
        <h1>Ремонт пластиковых окон</h1>
        <h2>Цены от 2500 ₽</h2>
        <p>Работаем Москва и Московская область. Гарантия 2 года.</p>
        <a href="/contacts">Заказать консультацию</a>
        <form><input name="phone"><button>Оставить заявку</button></form>
        <p>+7 (999) 123-45-67 info@example.ru</p>
      </body>
    </html>
    """

    analysis = SiteAnalyzer().analyze_html("https://example.ru", html)

    assert analysis.title == "Ремонт окон в Москве"
    assert "Ремонт пластиковых окон" in analysis.services
    assert analysis.prices == ["от 2500 ₽"]
    assert analysis.phones == ["+7 (999) 123-45-67"]
    assert analysis.emails == ["info@example.ru"]
    assert analysis.forms
    assert analysis.utps


def test_site_analyzer_reports_missing_lead_capture_risk() -> None:
    analysis = SiteAnalyzer().analyze_html(
        "https://example.ru",
        "<html><body><h1>Услуги</h1><p>Описание без телефона и форм.</p></body></html>",
    )

    assert any("lead form" in risk for risk in analysis.risks)
