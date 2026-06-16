from __future__ import annotations

from directolog.policy.engine import PolicyEngine, PolicyLimits
from directolog.schemas.actions import ActionType, PolicyDecision, ProposedAction


def engine() -> PolicyEngine:
    return PolicyEngine(
        PolicyLimits(max_daily_budget=5000, max_bid_increase=0.2, max_changes_per_run=30)
    )


def test_rejects_bid_increase_above_limit() -> None:
    action = ProposedAction(
        project_id=1,
        action_type=ActionType.increase_bid,
        payload={"increase": 0.25},
    )

    result = engine().evaluate(action)

    assert result.decision == PolicyDecision.reject
    assert "exceeds" in result.reason


def test_budget_changes_always_require_approval() -> None:
    action = ProposedAction(
        project_id=1,
        action_type=ActionType.update_daily_budget,
        payload={"new_daily_budget": 3000},
    )

    result = engine().evaluate(action)

    assert result.decision == PolicyDecision.require_approval


def test_budget_above_max_is_high_risk_approval() -> None:
    action = ProposedAction(
        project_id=1,
        action_type=ActionType.update_daily_budget,
        payload={"new_daily_budget": 6000},
    )

    result = engine().evaluate(action)

    assert result.decision == PolicyDecision.require_approval
    assert result.risk_level.value == "high"


def test_campaign_launch_requires_approval() -> None:
    action = ProposedAction(
        project_id=1,
        action_type=ActionType.create_campaign,
        payload={"Campaigns": []},
    )

    result = engine().evaluate(action)

    assert result.decision == PolicyDecision.require_approval


def test_package_over_change_limit_requires_approval_for_all() -> None:
    actions = [
        ProposedAction(
            project_id=1,
            action_type=ActionType.add_negative_keywords,
            payload={"Keywords": [str(index)]},
        )
        for index in range(31)
    ]

    result = engine().evaluate_package(actions)

    assert len(result.results) == 31
    assert all(item.decision == PolicyDecision.require_approval for item in result.results)
