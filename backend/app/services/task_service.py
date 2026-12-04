"""Task business logic.

Access to an existing task is checked by the PBAC guard before these functions
run. The one exception is ``task:complete``: that policy depends on the task's
state *after* the change, so it can only be evaluated once the requested
update has been merged - which is done here, still through ``authorize()``.
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import case, func, nulls_last, or_, select
from sqlalchemy.orm import Session, joinedload

from app.authorization import authorize, permissions_for
from app.authorization.attributes import project_attributes
from app.core.exceptions import BusinessRuleError, NotFoundError
from app.core.logging import get_logger
from app.models.project import Project
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.user import User
from app.schemas.common import PaginationParams
from app.schemas.task import (
    SortOrder,
    TaskCreate,
    TaskFilters,
    TaskPermissions,
    TaskResponse,
    TaskSortField,
    TaskUpdate,
)
from app.schemas.user import UserSummary
from app.services import activity_service

logger = get_logger(__name__)

TASK_ACTIONS = ["task:update", "task:delete", "task:complete"]
TRACKED_FIELDS = ("title", "description", "status", "priority", "assignee_id", "due_date")

PRIORITY_RANK = case(
    (Task.priority == TaskPriority.HIGH, 3),
    (Task.priority == TaskPriority.MEDIUM, 2),
    (Task.priority == TaskPriority.LOW, 1),
    else_=0,
)


# ------------------------------------------------------------------ queries
def get_task_or_404(db: Session, task_id: int) -> Task:
    task = db.scalar(
        select(Task)
        .options(joinedload(Task.project).selectinload(Project.members))
        .where(Task.id == task_id)
        .execution_options(populate_existing=True)
    )
    if task is None:
        raise NotFoundError("Task not found")
    return task


def list_tasks(
    db: Session, project: Project, filters: TaskFilters, pagination: PaginationParams
) -> tuple[list[Task], int]:
    query = select(Task).where(Task.project_id == project.id)
    if filters.search:
        pattern = f"%{filters.search.strip()}%"
        query = query.where(or_(Task.title.ilike(pattern), Task.description.ilike(pattern)))
    if filters.status:
        query = query.where(Task.status == filters.status)
    if filters.priority:
        query = query.where(Task.priority == filters.priority)
    if filters.assignee_id is not None:
        query = query.where(Task.assignee_id == filters.assignee_id)

    total = db.scalar(select(func.count()).select_from(query.subquery())) or 0

    sort_column = {
        TaskSortField.CREATED_AT: Task.created_at,
        TaskSortField.UPDATED_AT: Task.updated_at,
        TaskSortField.DUE_DATE: Task.due_date,
        TaskSortField.PRIORITY: PRIORITY_RANK,
        TaskSortField.TITLE: func.lower(Task.title),
    }[filters.sort_by]
    ordered = sort_column.asc() if filters.order == SortOrder.ASC else sort_column.desc()
    if filters.sort_by == TaskSortField.DUE_DATE:
        ordered = nulls_last(ordered)

    tasks = db.scalars(
        query.options(joinedload(Task.project).selectinload(Project.members))
        .order_by(ordered, Task.id.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).unique().all()
    return list(tasks), total


def to_response(task: Task, user: User) -> TaskResponse:
    perms = permissions_for(user, task, TASK_ACTIONS)
    return TaskResponse(
        id=task.id,
        project_id=task.project_id,
        project_name=task.project.name,
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        due_date=task.due_date,
        creator=UserSummary.model_validate(task.creator),
        assignee=UserSummary.model_validate(task.assignee) if task.assignee else None,
        completed_at=task.completed_at,
        created_at=task.created_at,
        updated_at=task.updated_at,
        permissions=TaskPermissions(**perms),
    )


# ---------------------------------------------------------------- commands
def _ensure_assignee_is_member(project: Project, assignee_id: int | None) -> None:
    if assignee_id is not None and assignee_id not in project.member_ids:
        raise BusinessRuleError("The assignee must be a member of the project", code="invalid_assignee")


def _proposed_state(task_fields: dict[str, Any], project: Project) -> dict[str, Any]:
    return {**task_fields, "project": project_attributes(project)}


def create_task(db: Session, project: Project, user: User, data: TaskCreate) -> Task:
    _ensure_assignee_is_member(project, data.assignee_id)
    fields = data.model_dump()
    if data.status == TaskStatus.COMPLETED:
        authorize(user, "task:complete", _proposed_state(fields, project))

    task = Task(**fields, project_id=project.id, creator_id=user.id)
    if task.status == TaskStatus.COMPLETED:
        task.completed_at = datetime.now(UTC)
    db.add(task)
    db.flush()
    activity_service.record(db, project_id=project.id, actor_id=user.id, action="task_created", task_id=task.id,
                            details={"title": task.title})
    db.commit()
    logger.info("Task created id=%s project=%s by=%s", task.id, project.id, user.id)
    return get_task_or_404(db, task.id)


def update_task(db: Session, task: Task, user: User, data: TaskUpdate) -> Task:
    changes = data.model_dump(exclude_unset=True)
    if "assignee_id" in changes:
        _ensure_assignee_is_member(task.project, changes["assignee_id"])

    before = {field: getattr(task, field) for field in TRACKED_FIELDS}
    after = {**before, **changes}

    # Task Completion policy: evaluated against the resulting state.
    if after["status"] == TaskStatus.COMPLETED:
        authorize(user, "task:complete", _proposed_state(after, task.project))

    for key, value in changes.items():
        setattr(task, key, value)

    if before["status"] != TaskStatus.COMPLETED and task.status == TaskStatus.COMPLETED:
        task.completed_at = datetime.now(UTC)
    elif task.status != TaskStatus.COMPLETED:
        task.completed_at = None

    delta = activity_service.diff(before, changes)
    if delta:
        action = "task_status_changed" if set(delta) == {"status"} else "task_updated"
        activity_service.record(db, project_id=task.project_id, actor_id=user.id, action=action, task_id=task.id,
                                details={"title": task.title, "changes": delta})
    db.commit()
    return get_task_or_404(db, task.id)


def delete_task(db: Session, task: Task, user: User) -> None:
    activity_service.record(db, project_id=task.project_id, actor_id=user.id, action="task_deleted", task_id=task.id,
                            details={"title": task.title})
    db.delete(task)
    db.commit()
    logger.info("Task deleted id=%s by=%s", task.id, user.id)
