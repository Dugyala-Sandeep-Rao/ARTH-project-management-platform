from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.authorization import get_policy_engine
from app.database.connection import get_db
from app.models.user import User
from app.schemas.common import DataResponse
from app.schemas.dashboard import DashboardResponse
from app.services import dashboard_service

router = APIRouter(tags=["Dashboard"])


@router.get("/dashboard", response_model=DataResponse[DashboardResponse])
def dashboard(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    """Project and task statistics across every project the user belongs to."""
    return DataResponse(data=dashboard_service.get_dashboard(db, user))


class PolicySummary(BaseModel):
    action: str
    description: str


@router.get("/policies", response_model=DataResponse[list[PolicySummary]], tags=["Authorization"])
def list_policies(_: User = Depends(get_current_user)):
    """The authorization policies currently loaded from the policy file (read-only)."""
    engine = get_policy_engine()
    return DataResponse(
        data=[PolicySummary(action=a, description=engine.get_policy(a).description) for a in engine.actions]
    )
