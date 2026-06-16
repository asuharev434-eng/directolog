from __future__ import annotations

from directolog.agents.orchestrator import DirectologOrchestrator
from directolog.schemas.agents import MediaPlanRequest, SiteAnalysis


async def test_fallback_media_plan_respects_forbidden_topics(monkeypatch) -> None:
    orchestrator = DirectologOrchestrator()
    monkeypatch.setattr(orchestrator.settings, "openai_api_key", None)
    request = MediaPlanRequest(
        site_url="https://example.ru",
        site_analysis=SiteAnalysis(
            url="https://example.ru",
            services=["Ремонт окон", "Запрещенный ремонт"],
            offers=["Заказать ремонт"],
            landing_pages=["https://example.ru"],
        ),
        region="Москва",
        geography="Москва и область",
        monthly_budget=90000,
        goal="заявки",
        target_cpa=1500,
        forbidden_topics="запрещенный",
    )

    plan = await orchestrator.build_media_plan(request)

    assert len(plan.campaigns) == 2
    keywords = [
        keyword
        for campaign in plan.campaigns
        for group in campaign.ad_groups
        for keyword in group.keywords
    ]
    assert all("запрещенный" not in keyword.lower() for keyword in keywords)
    assert any("fallback" in risk.lower() for risk in plan.risks)
