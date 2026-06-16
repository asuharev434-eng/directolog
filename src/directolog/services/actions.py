from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from directolog.db.models import AgentAction, ApprovalQueue, ProjectCredential
from directolog.integrations.yandex.direct import YandexCredentials
from directolog.policy.engine import PolicyEngine
from directolog.schemas.actions import PolicyDecision, PolicyResult, ProposedAction
from directolog.services.credentials import CredentialCipher


class ActionService:
    def __init__(self, session: Session, policy: PolicyEngine | None = None) -> None:
        self.session = session
        self.policy = policy or PolicyEngine()

    def record_and_route(self, actions: list[ProposedAction]) -> list[PolicyResult]:
        package_result = self.policy.evaluate_package(actions)
        for result in package_result.results:
            self._record_result(result)
        self.session.flush()
        return package_result.results

    def _record_result(self, result: PolicyResult) -> AgentAction:
        action = result.action
        record = AgentAction(
            project_id=action.project_id,
            agent_name=action.agent_name,
            action_type=action.action_type.value,
            status=result.decision.value,
            risk_level=result.risk_level.value,
            idempotency_key=action.idempotency_key,
            payload=action.payload,
            policy_result=result.model_dump(mode="json"),
        )
        self.session.add(record)
        self.session.flush()
        if result.decision == PolicyDecision.require_approval:
            self.session.add(
                ApprovalQueue(
                    project_id=action.project_id,
                    agent_action_id=record.id,
                    risk_level=result.risk_level.value,
                    reason=result.reason,
                    payload=action.payload,
                )
            )
        return record

    def approve(self, approval_id: int) -> ApprovalQueue:
        approval = self.session.get(ApprovalQueue, approval_id)
        if approval is None:
            raise ValueError("Approval not found.")
        approval.status = "approved"
        approval.resolved_at = datetime.now(UTC)
        if approval.agent_action_id:
            action = self.session.get(AgentAction, approval.agent_action_id)
            if action:
                action.status = "approved"
        self.session.flush()
        return approval

    def reject(self, approval_id: int) -> ApprovalQueue:
        approval = self.session.get(ApprovalQueue, approval_id)
        if approval is None:
            raise ValueError("Approval not found.")
        approval.status = "rejected"
        approval.resolved_at = datetime.now(UTC)
        if approval.agent_action_id:
            action = self.session.get(AgentAction, approval.agent_action_id)
            if action:
                action.status = "rejected"
        self.session.flush()
        return approval

    def get_direct_credentials(self, project_id: int) -> YandexCredentials | None:
        credential = (
            self.session.query(ProjectCredential)
            .filter(
                ProjectCredential.project_id == project_id,
                ProjectCredential.provider == "yandex_direct",
            )
            .order_by(ProjectCredential.id.desc())
            .first()
        )
        if credential is None:
            return None
        token = CredentialCipher().decrypt(credential.encrypted_token)
        return YandexCredentials(token=token, client_login=credential.client_login)


def action_payload_summary(payload: dict[str, Any]) -> str:
    return ", ".join(f"{key}={value}" for key, value in list(payload.items())[:5])
