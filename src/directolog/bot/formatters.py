from __future__ import annotations

from directolog.db.models import ApprovalQueue
from directolog.schemas.agents import MediaPlan, SiteAnalysis


def format_site_analysis(analysis: SiteAnalysis) -> str:
    services = ", ".join(analysis.services[:5]) or "not detected"
    contacts = ", ".join([*analysis.phones[:2], *analysis.emails[:2]]) or "not detected"
    risks = "\n".join(f"- {risk}" for risk in analysis.risks[:5]) or "- No critical risks detected"
    return (
        "Site analysis completed.\n"
        f"Title: {analysis.title or 'not detected'}\n"
        f"Services: {services}\n"
        f"Contacts/forms: {contacts}\n"
        f"Landing pages: {len(analysis.landing_pages)}\n"
        f"Risks:\n{risks}"
    )


def format_media_plan(plan: MediaPlan) -> str:
    lines = [
        f"Media plan: {plan.project_name}",
        plan.summary,
        f"Monthly budget: {plan.budget_monthly:.2f}",
    ]
    if plan.target_cpa is not None:
        lines.append(f"Target CPA: {plan.target_cpa:.2f}")
    for campaign in plan.campaigns:
        lines.append(
            f"\n{campaign.name}\n"
            f"Type: {campaign.campaign_type}, daily budget: {campaign.daily_budget:.2f}, "
            f"groups: {len(campaign.ad_groups)}"
        )
        for group in campaign.ad_groups[:3]:
            lines.append(
                f"- {group.name}: {len(group.keywords)} keywords, {len(group.ads)} ad variants"
            )
    if plan.risks:
        lines.append("\nRisks:")
        lines.extend(f"- {risk}" for risk in plan.risks[:8])
    return "\n".join(lines)


def format_approval(approval: ApprovalQueue) -> str:
    return (
        f"Approval #{approval.id}\n"
        f"Risk: {approval.risk_level}\n"
        f"Reason: {approval.reason}\n"
        f"Payload keys: {', '.join(approval.payload.keys())}"
    )
