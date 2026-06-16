from __future__ import annotations

from directolog.schemas.actions import ActionType, ProposedAction, RiskLevel
from directolog.schemas.agents import MediaPlan


def proposed_actions_from_media_plan(
    project_id: int, media_plan: MediaPlan
) -> list[ProposedAction]:
    actions: list[ProposedAction] = []
    for campaign in media_plan.campaigns:
        campaign_payload = {
            "Campaigns": [
                {
                    "Name": campaign.name,
                    "DailyBudget": {
                        "Amount": int(campaign.daily_budget * 1_000_000),
                        "Mode": "STANDARD",
                    },
                    "TextCampaign": {} if campaign.campaign_type == "search" else None,
                    "CpmBannerCampaign": None,
                }
            ]
        }
        actions.append(
            ProposedAction(
                project_id=project_id,
                agent_name="direct_strategist",
                action_type=ActionType.create_campaign,
                risk_level=RiskLevel.high,
                payload=campaign_payload,
            )
        )
        for group in campaign.ad_groups:
            actions.append(
                ProposedAction(
                    project_id=project_id,
                    agent_name="direct_api_executor",
                    action_type=ActionType.create_ad_group,
                    risk_level=RiskLevel.low,
                    payload={
                        "AdGroups": [
                            {
                                "Name": group.name,
                                "RegionIds": [],
                                "NegativeKeywords": {"Items": group.negative_keywords},
                            }
                        ]
                    },
                )
            )
            actions.append(
                ProposedAction(
                    project_id=project_id,
                    agent_name="keyword_agent",
                    action_type=ActionType.create_keywords,
                    risk_level=RiskLevel.low,
                    payload={"Keywords": [{"Keyword": keyword} for keyword in group.keywords]},
                )
            )
            actions.append(
                ProposedAction(
                    project_id=project_id,
                    agent_name="ad_copy_agent",
                    action_type=ActionType.create_ads,
                    risk_level=RiskLevel.low,
                    payload={
                        "Ads": [
                            {
                                "TextAd": {
                                    "Title": ad.title,
                                    "Text": ad.text,
                                    "Href": ad.utm,
                                }
                            }
                            for ad in group.ads
                        ]
                    },
                )
            )
    return actions
