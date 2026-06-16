from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from directolog.db.models import Budget, Project, ProjectCredential, Site, User
from directolog.schemas.agents import MediaPlan, MediaPlanRequest, SiteAnalysis
from directolog.services.credentials import CredentialCipher, mask_token


class ProjectService:
    def __init__(self, session: Session) -> None:
        self.session = session

    def get_or_create_user(self, telegram_id: int, username: str | None = None) -> User:
        user = self.session.query(User).filter(User.telegram_id == telegram_id).one_or_none()
        if user:
            if username and user.username != username:
                user.username = username
            return user
        user = User(telegram_id=telegram_id, username=username)
        self.session.add(user)
        self.session.flush()
        return user

    def create_project_from_request(
        self,
        user: User,
        request: MediaPlanRequest,
        media_plan: MediaPlan,
    ) -> Project:
        project = Project(
            user_id=user.id,
            name=media_plan.project_name,
            status="planned",
            goal=request.goal,
            region=request.region,
            geography=request.geography,
            forbidden_topics=request.forbidden_topics,
            target_cpa=Decimal(str(request.target_cpa)) if request.target_cpa is not None else None,
            media_plan=media_plan.model_dump(mode="json"),
        )
        self.session.add(project)
        self.session.flush()
        self.session.add(
            Site(
                project_id=project.id,
                url=str(request.site_url),
                analysis=request.site_analysis.model_dump(mode="json"),
            )
        )
        daily = Decimal(str(round(request.monthly_budget / 30, 2)))
        self.session.add(
            Budget(
                project_id=project.id,
                monthly_budget=Decimal(str(request.monthly_budget)),
                daily_budget=daily,
                target_cpa=Decimal(str(request.target_cpa))
                if request.target_cpa is not None
                else None,
            )
        )
        self.session.flush()
        return project

    def save_yandex_credentials(
        self,
        project_id: int,
        token: str,
        client_login: str | None,
        metrika_counter_id: str | None,
    ) -> ProjectCredential:
        credential = ProjectCredential(
            project_id=project_id,
            provider="yandex_direct",
            encrypted_token=CredentialCipher().encrypt(token),
            token_mask=mask_token(token),
            client_login=client_login,
            metrika_counter_id=metrika_counter_id,
        )
        self.session.add(credential)
        self.session.flush()
        return credential

    def latest_site_analysis(self, project_id: int) -> SiteAnalysis | None:
        site = (
            self.session.query(Site)
            .filter(Site.project_id == project_id)
            .order_by(Site.id.desc())
            .first()
        )
        if site and site.analysis:
            return SiteAnalysis.model_validate(site.analysis)
        return None
