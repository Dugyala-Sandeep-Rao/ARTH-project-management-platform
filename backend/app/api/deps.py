"""FastAPI dependencies: database session, authentication and PBAC guards.

Guards load a resource and run ``authorize(user, action, resource)`` before the
endpoint body executes, so routers stay declarative and services contain only
business logic:

    def update_project(project: Project = Depends(project_guard("project:update"))): ...
"""

from collections.abc import Callable

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.authorization import authorize
from app.core.exceptions import AuthenticationError
from app.core.security import TokenPayload, decode_token
from app.database.connection import get_db
from app.models.project import Project
from app.models.task import Task
from app.models.user import User
from app.services import auth_service, project_service, task_service

bearer_scheme = HTTPBearer(auto_error=False, description="JWT access token")


def get_access_token_payload(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> TokenPayload:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthenticationError("Not authenticated", code="not_authenticated")
    payload = decode_token(credentials.credentials, "access")
    if auth_service.is_revoked(db, payload.jti):
        raise AuthenticationError("Token has been revoked", code="token_revoked")
    return payload


def get_current_user(
    payload: TokenPayload = Depends(get_access_token_payload),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, payload.subject)
    if user is None:
        raise AuthenticationError("User no longer exists", code="invalid_token")
    return user


def project_guard(action: str) -> Callable[..., Project]:
    def dependency(
        project_id: int,
        db: Session = Depends(get_db),
        user: User = Depends(get_current_user),
    ) -> Project:
        project = project_service.get_project_or_404(db, project_id)
        authorize(user, action, project)
        return project

    dependency.__name__ = f"guard_{action.replace(':', '_')}"
    return dependency


def task_guard(action: str) -> Callable[..., Task]:
    def dependency(
        task_id: int,
        db: Session = Depends(get_db),
        user: User = Depends(get_current_user),
    ) -> Task:
        task = task_service.get_task_or_404(db, task_id)
        authorize(user, action, task)
        return task

    dependency.__name__ = f"guard_{action.replace(':', '_')}"
    return dependency
