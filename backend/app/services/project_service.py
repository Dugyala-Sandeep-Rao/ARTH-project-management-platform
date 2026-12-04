"""Project & membership business logic.

Authorization is NOT decided here: routers obtain resources through PBAC guards
(app/api/deps.py) before calling these functions.
"""

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.authorization import permissions_for
from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.models.project import Project, ProjectMember, ProjectStatus
from app.models.task import Task, TaskStatus
from app.models.user import User
from app.schemas.common import PaginationParams
from app.schemas.project import (
    MemberResponse,
    ProjectCreate,
    ProjectPermissions,
    ProjectResponse,
    ProjectUpdate,
    TaskCounts,
)
from app.schemas.user import UserSummary
from app.services import activity_service

logger = get_logger(__name__)

PROJECT_ACTIONS = ["project:update", "project:delete", "project:add_member", "project:view_activity", "task:create"]


# ------------------------------------------------------------------ queries
def get_project_or_404(db: Session, project_id: int) -> Project:
    project = db.scalar(
        select(Project)
        .options(selectinload(Project.members))
        .where(Project.id == project_id)
        .execution_options(populate_existing=True)
    )
    if project is None:
        raise NotFoundError("Project not found")
    return project


def member_project_ids(user_id: int):
    """Sub-select of project ids the user belongs to (mirrors the project:view policy for list queries)."""
    return select(ProjectMember.project_id).where(ProjectMember.user_id == user_id)


def list_projects(
    db: Session,
    user: User,
    pagination: PaginationParams,
    search: str | None = None,
    status: ProjectStatus | None = None,
) -> tuple[list[Project], int]:
    query = select(Project).where(Project.id.in_(member_project_ids(user.id)))
    if search:
        pattern = f"%{search.strip()}%"
        query = query.where(or_(Project.name.ilike(pattern), Project.description.ilike(pattern)))
    if status:
        query = query.where(Project.status == status)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0
    projects = db.scalars(
        query.options(selectinload(Project.members))
        .order_by(Project.updated_at.desc(), Project.id.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()
    return list(projects), total


def task_counts(db: Session, project_ids: list[int]) -> dict[int, TaskCounts]:
    counts = {pid: TaskCounts() for pid in project_ids}
    if not project_ids:
        return counts
    rows = db.execute(
        select(Task.project_id, Task.status, func.count())
        .where(Task.project_id.in_(project_ids))
        .group_by(Task.project_id, Task.status)
    ).all()
    for project_id, status, count in rows:
        bucket = counts[project_id]
        setattr(bucket, TaskStatus(status).value, count)
        bucket.total += count
    return counts


def to_response(project: Project, user: User, counts: TaskCounts | None = None) -> ProjectResponse:
    perms = permissions_for(user, project, PROJECT_ACTIONS)
    return ProjectResponse(
        id=project.id,
        name=project.name,
        description=project.description,
        status=project.status,
        owner=UserSummary.model_validate(project.owner),
        member_count=len(project.members),
        task_counts=counts or TaskCounts(),
        permissions=ProjectPermissions(
            update=perms["update"],
            delete=perms["delete"],
            add_member=perms["add_member"],
            view_activity=perms["view_activity"],
            create_task=perms["create"],
        ),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


# ---------------------------------------------------------------- commands
def create_project(db: Session, user: User, data: ProjectCreate) -> Project:
    project = Project(name=data.name, description=data.description, owner_id=user.id)
    project.members.append(ProjectMember(user_id=user.id))  # the owner is always a member
    db.add(project)
    db.flush()
    activity_service.record(db, project_id=project.id, actor_id=user.id, action="project_created",
                            details={"name": project.name})
    db.commit()
    logger.info("Project created id=%s owner=%s", project.id, user.id)
    return get_project_or_404(db, project.id)


def update_project(db: Session, project: Project, user: User, data: ProjectUpdate) -> Project:
    changes = data.model_dump(exclude_unset=True)
    before = {key: getattr(project, key) for key in changes}
    for key, value in changes.items():
        setattr(project, key, value)
    delta = activity_service.diff(before, changes)
    if delta:
        activity_service.record(db, project_id=project.id, actor_id=user.id, action="project_updated",
                                details={"changes": delta})
    db.commit()
    return get_project_or_404(db, project.id)


def delete_project(db: Session, project: Project) -> None:
    db.delete(project)
    db.commit()
    logger.info("Project deleted id=%s", project.id)


# ----------------------------------------------------------------- members
def list_members(project: Project) -> list[MemberResponse]:
    members = sorted(project.members, key=lambda m: (m.user_id != project.owner_id, m.added_at))
    return [
        MemberResponse(user=UserSummary.model_validate(m.user), is_owner=m.user_id == project.owner_id,
                       added_at=m.added_at)
        for m in members
    ]


def add_member(db: Session, project: Project, actor: User, email: str) -> list[MemberResponse]:
    user = db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        raise NotFoundError("No user is registered with this email", code="user_not_found")
    if user.id in project.member_ids:
        raise ConflictError("User is already a member of this project", code="already_member")

    project.members.append(ProjectMember(user_id=user.id))
    activity_service.record(db, project_id=project.id, actor_id=actor.id, action="member_added",
                            details={"user_id": user.id, "user_name": user.name})
    db.commit()
    return list_members(get_project_or_404(db, project.id))


def remove_member(db: Session, project: Project, actor: User, user_id: int) -> None:
    membership = next((m for m in project.members if m.user_id == user_id), None)
    if membership is None:
        raise NotFoundError("User is not a member of this project", code="member_not_found")

    # Open tasks assigned to a departing member go back to the unassigned pool
    # (completed tasks keep their assignee as a historical record).
    open_tasks = select(Task).where(
        Task.project_id == project.id, Task.assignee_id == user_id, Task.status != TaskStatus.COMPLETED
    )
    for task in db.scalars(open_tasks):
        task.assignee_id = None

    project.members.remove(membership)
    activity_service.record(db, project_id=project.id, actor_id=actor.id, action="member_removed",
                            details={"user_id": user_id, "user_name": membership.user.name})
    db.commit()
