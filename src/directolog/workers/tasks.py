from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from directolog.agents.orchestrator import DirectologOrchestrator
from directolog.db.models import MetricDaily, Project
from directolog.db.session import session_scope
from directolog.services.actions import ActionService
from directolog.services.yandex_executor import YandexActionExecutor
from directolog.workers.celery_app import celery_app


@celery_app.task(name="directolog.workers.tasks.daily_optimizer")
def daily_optimizer() -> dict:
    processed = 0
    with session_scope() as session:
        projects = session.query(Project).filter(Project.status.in_(["active", "planned"])).all()
        for project in projects:
            metrics = (
                session.query(MetricDaily)
                .filter(
                    MetricDaily.project_id == project.id,
                    MetricDaily.date >= (datetime.now(UTC).date() - timedelta(days=7)),
                )
                .all()
            )
            rows = [
                {
                    "campaign_id": metric.campaign_id,
                    "clicks": metric.clicks,
                    "conversions": metric.conversions,
                    "cost": float(metric.cost),
                    "target_cpa": float(project.target_cpa) if project.target_cpa else None,
                }
                for metric in metrics
            ]
            proposal = asyncio.run(
                DirectologOrchestrator().propose_optimization(
                    project_id=project.id,
                    metrics=rows,
                    uses_metrica_goals=any(row["conversions"] is not None for row in rows),
                )
            )
            ActionService(session).record_and_route(proposal.actions)
            processed += 1
    return {"processed_projects": processed}


@celery_app.task(name="directolog.workers.tasks.execute_project_actions")
def execute_project_actions(project_id: int) -> dict:
    with session_scope() as session:
        action_service = ActionService(session)
        credentials = action_service.get_direct_credentials(project_id)
        if credentials is None:
            return {"project_id": project_id, "executed": 0, "mode": "recommendation_only"}
        results = asyncio.run(YandexActionExecutor(session, credentials).execute_ready(project_id))
        return {"project_id": project_id, "executed": len(results), "mode": "direct_api"}
