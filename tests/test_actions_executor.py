from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from directolog.db.base import Base
from directolog.db.models import AgentAction, Project, User
from directolog.integrations.yandex.direct import YandexCredentials
from directolog.services.actions import ActionService
from directolog.services.yandex_executor import YandexActionExecutor


def make_session():
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)()


def create_project(session) -> Project:
    user = User(telegram_id=1, username="tester")
    session.add(user)
    session.flush()
    project = Project(user_id=user.id, name="project")
    session.add(project)
    session.flush()
    return project


def test_no_credentials_keeps_project_recommendation_only() -> None:
    session = make_session()
    project = create_project(session)

    credentials = ActionService(session).get_direct_credentials(project.id)

    assert credentials is None


async def test_yandex_executor_maps_campaign_action_to_campaigns_service() -> None:
    session = make_session()
    project = create_project(session)
    action = AgentAction(
        project_id=project.id,
        agent_name="direct_api_executor",
        action_type="create_campaign",
        status="approved",
        risk_level="high",
        idempotency_key="test-key",
        payload={"Campaigns": [{"Name": "Test"}]},
    )
    session.add(action)
    session.flush()
    fake_client = FakeDirectClient()

    result = await YandexActionExecutor(
        session,
        YandexCredentials(token="token"),
        client=fake_client,
    ).execute_action(action)

    assert result == {"ok": True}
    assert fake_client.calls == [("campaigns", "add", {"Campaigns": [{"Name": "Test"}]})]
    assert action.status == "executed"


class FakeDirectClient:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []

    async def campaigns(self, method: str, params: dict) -> dict:
        self.calls.append(("campaigns", method, params))
        return {"ok": True}
