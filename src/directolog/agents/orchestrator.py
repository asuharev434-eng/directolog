from __future__ import annotations

import asyncio
from urllib.parse import quote, urlparse

from directolog.config import get_settings
from directolog.schemas.actions import ActionType, ProposedAction, RiskLevel
from directolog.schemas.agents import (
    AdGroupPlan,
    AdVariant,
    CampaignPlan,
    ExperimentPlan,
    MediaPlan,
    MediaPlanRequest,
    OptimizationProposal,
)

from .prompts import ORCHESTRATOR_INSTRUCTIONS


class DirectologOrchestrator:
    def __init__(self, model: str | None = None) -> None:
        self.settings = get_settings()
        self.model = model or self.settings.openai_model

    async def build_media_plan(self, request: MediaPlanRequest) -> MediaPlan:
        if not self.settings.openai_api_key:
            return self._fallback_media_plan(request)
        try:
            return await self._llm_media_plan(request)
        except Exception:
            return self._fallback_media_plan(request)

    async def propose_optimization(
        self,
        project_id: int,
        metrics: list[dict],
        uses_metrica_goals: bool,
    ) -> OptimizationProposal:
        if not metrics:
            return OptimizationProposal(
                summary="Not enough data for optimization yet.",
                uses_metrica_goals=uses_metrica_goals,
                actions=[],
            )
        actions: list[ProposedAction] = []
        for row in metrics[:10]:
            clicks = int(row.get("clicks", 0) or 0)
            conversions = int(row.get("conversions", 0) or 0)
            cost = float(row.get("cost", 0) or 0)
            campaign_id = row.get("campaign_id")
            if clicks >= 20 and conversions == 0:
                actions.append(
                    ProposedAction(
                        project_id=project_id,
                        agent_name="optimizer",
                        action_type=ActionType.decrease_bid,
                        entity_id=str(campaign_id) if campaign_id else None,
                        risk_level=RiskLevel.low,
                        payload={
                            "campaign_id": campaign_id,
                            "decrease": 0.1,
                            "reason": "Clicks without conversions.",
                        },
                    )
                )
            elif conversions > 0 and cost / max(conversions, 1) < float(
                row.get("target_cpa", 10**9)
            ):
                actions.append(
                    ProposedAction(
                        project_id=project_id,
                        agent_name="optimizer",
                        action_type=ActionType.increase_bid,
                        entity_id=str(campaign_id) if campaign_id else None,
                        risk_level=RiskLevel.medium,
                        payload={
                            "campaign_id": campaign_id,
                            "increase": 0.15,
                            "reason": "CPA below target.",
                        },
                    )
                )
        return OptimizationProposal(
            summary="Generated conservative daily optimization actions.",
            actions=actions,
            uses_metrica_goals=uses_metrica_goals,
        )

    def initial_experiment_plan(self, media_plan: MediaPlan) -> ExperimentPlan:
        variants = []
        for campaign in media_plan.campaigns:
            for group in campaign.ad_groups:
                variants.extend(
                    [
                        f"{campaign.name}/{group.name}: ad {idx + 1}"
                        for idx, _ in enumerate(group.ads)
                    ]
                )
        return ExperimentPlan(
            name="Initial ad copy and landing test",
            duration_days=7,
            variants=variants[:50],
            success_metric="CPA if Metrica goals are connected; otherwise CTR and CPC.",
        )

    async def _llm_media_plan(self, request: MediaPlanRequest) -> MediaPlan:
        from agents import Agent, Runner

        agent = Agent(
            name="Directolog Orchestrator",
            instructions=ORCHESTRATOR_INSTRUCTIONS,
            model=self.model,
            output_type=MediaPlan,
        )
        result = await Runner.run(agent, request.model_dump_json())
        output = result.final_output
        if isinstance(output, MediaPlan):
            return output
        return MediaPlan.model_validate(output)

    def _fallback_media_plan(self, request: MediaPlanRequest) -> MediaPlan:
        services = (
            request.site_analysis.services or request.site_analysis.offers or ["Основные услуги"]
        )
        services = services[:4]
        landing = str(request.site_url)
        monthly = float(request.monthly_budget)
        search_budget = round(monthly / 30 * 0.7, 2)
        rsya_budget = round(monthly / 30 * 0.3, 2)
        campaigns = [
            self._campaign("Поиск", "search", search_budget, services, request, landing),
            self._campaign("РСЯ", "rsya", rsya_budget, services[:3], request, landing),
        ]
        return MediaPlan(
            project_name=urlparse(str(request.site_url)).netloc or "Directolog project",
            summary="Медиаплан Search + РСЯ создан по данным сайта и вводным пользователя.",
            budget_monthly=monthly,
            target_cpa=request.target_cpa,
            campaigns=campaigns,
            risks=request.site_analysis.risks
            + ["План создан fallback-алгоритмом без живого OpenAI API."],
            questions=[],
        )

    def _campaign(
        self,
        suffix: str,
        campaign_type: str,
        daily_budget: float,
        services: list[str],
        request: MediaPlanRequest,
        landing: str,
    ) -> CampaignPlan:
        groups = [self._group(service, campaign_type, request, landing) for service in services]
        return CampaignPlan(
            name=f"{request.region} | {suffix} | {request.goal}",
            campaign_type=campaign_type,  # type: ignore[arg-type]
            daily_budget=daily_budget,
            regions=[request.region, request.geography],
            goal=request.goal,
            ad_groups=groups,
        )

    def _group(
        self,
        service: str,
        campaign_type: str,
        request: MediaPlanRequest,
        landing: str,
    ) -> AdGroupPlan:
        base = self._sanitize_phrase(service)
        forbidden = self._split_forbidden(request.forbidden_topics)
        keywords = [
            base,
            f"{base} {request.region}",
            f"{base} цена",
            f"заказать {base}",
        ]
        keywords = [kw for kw in keywords if not self._contains_forbidden(kw, forbidden)]
        negatives = ["бесплатно", "вакансии", "работа", "скачать", *forbidden]
        ads = [
            self._ad_variant(base, request, landing, 1),
            self._ad_variant(base, request, landing, 2),
        ]
        return AdGroupPlan(
            name=f"{campaign_type.upper()} | {base[:80]}",
            landing_url=landing,
            keywords=keywords,
            negative_keywords=list(dict.fromkeys(negatives)),
            ads=ads,
        )

    def _ad_variant(
        self,
        service: str,
        request: MediaPlanRequest,
        landing: str,
        variant: int,
    ) -> AdVariant:
        title = f"{service[:45]} в {request.region}" if variant == 1 else f"Закажите {service[:45]}"
        text = (
            f"{request.goal.capitalize()}: подберем решение и рассчитаем стоимость."
            if variant == 1
            else "Оставьте заявку на сайте. Быстрый ответ и понятные условия."
        )
        content = quote(f"ad_{variant}_{service[:20]}".lower().replace(" ", "_"))
        term = quote("{keyword}")
        utm = (
            f"{landing}{'&' if '?' in landing else '?'}utm_source=yandex&utm_medium=cpc"
            f"&utm_campaign={{campaign_id}}&utm_content={content}&utm_term={term}"
        )
        return AdVariant(
            title=title[:56],
            text=text[:81],
            sitelinks=["Услуги", "Цены", "Контакты"],
            callouts=["Быстрый расчет", "Работаем по договору", "Консультация"],
            utm=utm,
        )

    def _split_forbidden(self, value: str | None) -> list[str]:
        if not value:
            return []
        return [item.strip().lower() for item in value.replace(";", ",").split(",") if item.strip()]

    def _contains_forbidden(self, value: str, forbidden: list[str]) -> bool:
        lower = value.lower()
        return any(item in lower for item in forbidden)

    def _sanitize_phrase(self, value: str) -> str:
        return " ".join(value.replace("|", " ").split())[:120] or "услуги"


def build_media_plan_sync(request: MediaPlanRequest) -> MediaPlan:
    return asyncio.run(DirectologOrchestrator().build_media_plan(request))
