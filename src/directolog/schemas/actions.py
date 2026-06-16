from __future__ import annotations

from enum import StrEnum
from uuid import uuid4

from pydantic import BaseModel, Field


class RiskLevel(StrEnum):
    low = "low"
    medium = "medium"
    high = "high"


class ActionType(StrEnum):
    create_campaign = "create_campaign"
    create_ad_group = "create_ad_group"
    create_ads = "create_ads"
    create_keywords = "create_keywords"
    increase_bid = "increase_bid"
    decrease_bid = "decrease_bid"
    update_daily_budget = "update_daily_budget"
    update_strategy = "update_strategy"
    pause_keywords = "pause_keywords"
    add_negative_keywords = "add_negative_keywords"
    update_ads = "update_ads"


class ProposedAction(BaseModel):
    project_id: int
    action_type: ActionType
    payload: dict
    agent_name: str = "optimizer"
    entity_id: str | None = None
    risk_level: RiskLevel = RiskLevel.low
    idempotency_key: str = Field(default_factory=lambda: str(uuid4()))


class PolicyDecision(StrEnum):
    auto_apply = "auto_apply"
    require_approval = "require_approval"
    reject = "reject"


class PolicyResult(BaseModel):
    decision: PolicyDecision
    risk_level: RiskLevel
    reason: str
    action: ProposedAction


class ActionPackageResult(BaseModel):
    results: list[PolicyResult]

    @property
    def has_rejections(self) -> bool:
        return any(item.decision == PolicyDecision.reject for item in self.results)

    @property
    def requires_approval(self) -> bool:
        return any(item.decision == PolicyDecision.require_approval for item in self.results)
