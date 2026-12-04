from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, project_guard
from app.authorization import authorize
from app.database.connection import get_db
from app.models.project import Project, ProjectStatus
from app.models.user import User
from app.schemas.common import DataResponse, ErrorResponse, PaginatedResponse, PaginationMeta, PaginationParams
from app.schemas.project import (
    ActivityResponse,
    MemberAdd,
    MemberResponse,
    ProjectCreate,
    ProjectResponse,
    ProjectUpdate,
)
from app.services import activity_service, project_service

router = APIRouter(prefix="/projects", tags=["Projects"])

ERRORS = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse, "description": "Denied by an authorization policy"},
    404: {"model": ErrorResponse},
}


def _respond(db: Session, project: Project, user: User) -> DataResponse[ProjectResponse]:
    counts = project_service.task_counts(db, [project.id])[project.id]
    return DataResponse(data=project_service.to_response(project, user, counts))


@router.get("", response_model=PaginatedResponse[ProjectResponse], responses=ERRORS)
def list_projects(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, max_length=150, description="Matches name or description"),
    status_filter: ProjectStatus | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Projects the current user is a member of (Project Visibility policy)."""
    pagination = PaginationParams(page=page, page_size=page_size)
    projects, total = project_service.list_projects(db, user, pagination, search, status_filter)
    counts = project_service.task_counts(db, [p.id for p in projects])
    return PaginatedResponse(
        data=[project_service.to_response(p, user, counts[p.id]) for p in projects],
        meta=PaginationMeta.build(page, page_size, total),
    )


@router.post("", response_model=DataResponse[ProjectResponse], status_code=status.HTTP_201_CREATED, responses=ERRORS)
def create_project(payload: ProjectCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    project = project_service.create_project(db, user, payload)
    return _respond(db, project, user)


@router.get("/{project_id}", response_model=DataResponse[ProjectResponse], responses=ERRORS)
def get_project(
    project: Project = Depends(project_guard("project:view")),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return _respond(db, project, user)


@router.patch("/{project_id}", response_model=DataResponse[ProjectResponse], responses=ERRORS)
def update_project(
    payload: ProjectUpdate,
    project: Project = Depends(project_guard("project:update")),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    project = project_service.update_project(db, project, user, payload)
    return _respond(db, project, user)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
def delete_project(project: Project = Depends(project_guard("project:delete")), db: Session = Depends(get_db)):
    project_service.delete_project(db, project)


# ----------------------------------------------------------------- members
@router.get("/{project_id}/members", response_model=DataResponse[list[MemberResponse]], responses=ERRORS)
def list_members(project: Project = Depends(project_guard("project:view"))):
    return DataResponse(data=project_service.list_members(project))


@router.post(
    "/{project_id}/members",
    response_model=DataResponse[list[MemberResponse]],
    status_code=status.HTTP_201_CREATED,
    responses={**ERRORS, 409: {"model": ErrorResponse}},
)
def add_member(
    payload: MemberAdd,
    project: Project = Depends(project_guard("project:add_member")),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Add a registered user to the project by email."""
    return DataResponse(data=project_service.add_member(db, project, user, payload.email))


@router.delete("/{project_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
def remove_member(
    user_id: int,
    project: Project = Depends(project_guard("project:view")),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """The owner can remove members; a member can remove themselves (leave)."""
    # This policy needs request context (who is being removed), so it is
    # evaluated here rather than in the generic guard.
    authorize(user, "project:remove_member", project, context={"target_user_id": user_id})
    project_service.remove_member(db, project, user, user_id)


# ---------------------------------------------------------------- activity
@router.get("/{project_id}/activity", response_model=PaginatedResponse[ActivityResponse], responses=ERRORS)
def project_activity(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    project: Project = Depends(project_guard("project:view_activity")),
    db: Session = Depends(get_db),
):
    entries, total = activity_service.list_for_project(db, project.id, PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse(
        data=[ActivityResponse.model_validate(e) for e in entries],
        meta=PaginationMeta.build(page, page_size, total),
    )
