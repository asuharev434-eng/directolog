from __future__ import annotations

from dataclasses import dataclass

from directolog.config import Settings, get_settings
from directolog.schemas.actions import (
    ActionPackageResult,
    ActionType,
    PolicyDecision,
    PolicyResult,
    ProposedAction,
    RiskLevel,
)


@dataclass(frozen=True)
class PolicyLimits:
    max_daily_budget: float
    max_bid_increase: float
    max_changes_per_run: int

    @classmethod
    def from_settings(cls, settings: Settings | None = None) -> PolicyLimits:
        settings = settings or get_settings()
        return cls(
            max_daily_budget=settings.max_daily_budget,
            max_bid_increase=settings.max_bid_increase,
            max_changes_per_run=settings.max_changes_per_run,
        )


class PolicyEngine:
    def __init__(self, limits: PolicyLimits | None = None) -> None:
        self.limits = limits or PolicyLimits.from_settings()

    def evaluate_package(self, actions: list[ProposedAction]) -> ActionPackageResult:
        package_over_limit = len(actions) > self.limits.max_changes_per_run
        results = [
            self.evaluate(action, package_over_limit=package_over_limit) for action in actions
        ]
        return ActionPackageResult(results=results)

    def evaluate(self, action: ProposedAction, package_over_limit: bool = False) -> PolicyResult:
        if package_over_limit:
            return PolicyResult(
                decision=PolicyDecision.require_approval,
                risk_level=RiskLevel.high,
                reason=f"Package has more than {self.limits.max_changes_per_run} changes.",
                action=action,
            )

        if action.action_type == ActionType.increase_bid:
            increase = float(action.payload.get("increase", 0))
            if increase > self.limits.max_bid_increase:
                reason = f"Bid increase {increase:.2%} exceeds {self.limits.max_bid_increase:.2%}."
                return PolicyResult(
                    decision=PolicyDecision.reject,
                    risk_level=RiskLevel.high,
                    reason=reason,
                    action=action,
                )
            return PolicyResult(
                decision=PolicyDecision.auto_apply,
                risk_level=RiskLevel.medium,
                reason="Bid increase is within the configured limit.",
                action=action,
            )

        if action.action_type == ActionType.update_daily_budget:
            new_daily_budget = float(action.payload.get("new_daily_budget", 0))
            risk = (
                RiskLevel.high
                if new_daily_budget > self.limits.max_daily_budget
                else RiskLevel.medium
            )
            reason = "Daily budget changes always require human approval."
            if new_daily_budget > self.limits.max_daily_budget:
                reason = (
                    f"New daily budget {new_daily_budget:.2f} exceeds "
                    f"{self.limits.max_daily_budget:.2f}."
                )
            return PolicyResult(
                decision=PolicyDecision.require_approval,
                risk_level=risk,
                reason=reason,
                action=action,
            )

        if action.action_type in {
            ActionType.create_campaign,
            ActionType.update_strategy,
            ActionType.pause_keywords,
        }:
            return PolicyResult(
                decision=PolicyDecision.require_approval,
                risk_level=RiskLevel.high
                if action.action_type != ActionType.pause_keywords
                else RiskLevel.medium,
                reason=f"{action.action_type.value} requires human approval.",
                action=action,
            )

        return PolicyResult(
            decision=PolicyDecision.auto_apply,
            risk_level=action.risk_level,
            reason="Action is within policy limits.",
            action=action,
        )
