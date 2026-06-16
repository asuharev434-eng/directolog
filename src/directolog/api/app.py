from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from sqlalchemy.orm import Session

from directolog.db.session import get_db
from directolog.services.actions import ActionService


def create_app() -> FastAPI:
    app = FastAPI(title="Directolog API", version="0.1.0")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/telegram/webhook")
    async def telegram_webhook() -> dict[str, str]:
        return {"status": "not_configured"}

    @app.post("/admin/approvals/{approval_id}/approve")
    def approve(approval_id: int, db: Session = Depends(get_db)) -> dict:
        try:
            approval = ActionService(db).approve(approval_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"id": approval.id, "status": approval.status}

    @app.post("/admin/approvals/{approval_id}/reject")
    def reject(approval_id: int, db: Session = Depends(get_db)) -> dict:
        try:
            approval = ActionService(db).reject(approval_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"id": approval.id, "status": approval.status}

    return app
