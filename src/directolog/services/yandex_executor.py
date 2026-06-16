from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy.orm import Session

from directolog.db.models import AgentAction
from directolog.integrations.yandex.direct import YandexCredentials, YandexDirectClient


class YandexActionExecutor:
    def __init__(
        self,
        session: Session,
        credentials: YandexCredentials,
        client: YandexDirectClient | None = None,
    ) -> None:
        self.session = session
        self.client = client or YandexDirectClient(credentials)

    async def execute_action(self, action: AgentAction) -> dict:
        payload = action.payload
        result: dict
        match action.action_type:
            case "create_campaign":
                result = await self.client.campaigns("add", payload)
            case "create_ad_group":
                result = await self.client.ad_groups("add", payload)
            case "create_ads":
                result = await self.client.ads("add", payload)
            case "create_keywords":
                result = await self.client.keywords("add", payload)
            case "increase_bid" | "decrease_bid":
                result = await self.client.bids("set", payload)
            case "add_negative_keywords" | "pause_keywords":
                result = await self.client.keywords("update", payload)
            case "update_ads":
                result = await self.client.ads("update", payload)
            case "update_daily_budget" | "update_strategy":
                result = await self.client.campaigns("update", payload)
            case _:
                raise ValueError(f"Unsupported action type: {action.action_type}")

        action.after_snapshot = result
        action.status = "executed"
        action.executed_at = datetime.now(UTC)
        self.session.flush()
        return result

    async def execute_ready(self, project_id: int) -> list[dict]:
        actions = (
            self.session.query(AgentAction)
            .filter(
                AgentAction.project_id == project_id,
                AgentAction.status.in_(["auto_apply", "approved"]),
            )
            .order_by(AgentAction.id.asc())
            .all()
        )
        results = []
        for action in actions:
            results.append(await self.execute_action(action))
        return results
