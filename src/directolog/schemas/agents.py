from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl

from directolog.schemas.actions import ProposedAction


class ExtractedPage(BaseModel):
    url: str
    title: str | None = None
    headings: list[str] = Field(default_factory=list)
    text_excerpt: str = ""


class SiteAnalysis(BaseModel):
    url: str
    title: str | None = None
    pages: list[ExtractedPage] = Field(default_factory=list)
    offers: list[str] = Field(default_factory=list)
    services: list[str] = Field(default_factory=list)
    prices: list[str] = Field(default_factory=list)
    regions: list[str] = Field(default_factory=list)
    forms: list[str] = Field(default_factory=list)
    phones: list[str] = Field(default_factory=list)
    emails: list[str] = Field(default_factory=list)
    utps: list[str] = Field(default_factory=list)
    landing_pages: list[str] = Field(default_factory=list)
    robots_flags: list[str] = Field(default_factory=list)
    risks: list[str] = Field(default_factory=list)


class AdVariant(BaseModel):
    title: str
    text: str
    sitelinks: list[str] = Field(default_factory=list)
    callouts: list[str] = Field(default_factory=list)
    utm: str


class AdGroupPlan(BaseModel):
    name: str
    landing_url: str
    keywords: list[str]
    negative_keywords: list[str] = Field(default_factory=list)
    ads: list[AdVariant]


class CampaignPlan(BaseModel):
    name: str
    campaign_type: Literal["search", "rsya"]
    daily_budget: float
    regions: list[str]
    goal: str
    ad_groups: list[AdGroupPlan]


class MediaPlan(BaseModel):
    project_name: str
    summary: str
    budget_monthly: float
    target_cpa: float | None = None
    campaigns: list[CampaignPlan]
    risks: list[str] = Field(default_factory=list)
    questions: list[str] = Field(default_factory=list)


class KeywordPlan(BaseModel):
    groups: list[AdGroupPlan]
    global_negative_keywords: list[str] = Field(default_factory=list)


class AdCopyPlan(BaseModel):
    groups: list[AdGroupPlan]


class ExperimentPlan(BaseModel):
    name: str
    duration_days: int = 7
    variants: list[str]
    success_metric: str


class OptimizationProposal(BaseModel):
    summary: str
    actions: list[ProposedAction]
    uses_metrica_goals: bool = False


class MediaPlanRequest(BaseModel):
    site_url: HttpUrl
    site_analysis: SiteAnalysis
    region: str
    geography: str
    monthly_budget: float
    goal: str
    target_cpa: float | None = None
    forbidden_topics: str | None = None
