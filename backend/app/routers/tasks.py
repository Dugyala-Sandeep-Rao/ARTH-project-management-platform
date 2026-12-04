from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, project_guard, task_guard
from app.database.connection import get_db
from app.models.project import Project
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.user import User
from app.schemas.common import DataResponse, ErrorResponse, PaginatedResponse, PaginationMeta, PaginationParams
from app.schemas.task import SortOrder, TaskCreate, TaskFilters, TaskResponse, TaskSortField, TaskUpdate
from app.services import task_service

router = APIRouter(tags=["Tasks"])

ERRORS = {
    401: {"model": ErrorResponse},
    403: {"model": ErrorResponse, "description": "Denied by an authorization policy"},
    404: {"model": ErrorResponse},
    422: {"model": ErrorResponse},
}


@router.get("/projects/{project_id}/tasks", response_model=PaginatedResponse[TaskResponse], responses=ERRORS)
def list_tasks(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    search: str | None = Query(None, max_length=200, description="Matches title or description"),
    status_filter: TaskStatus | None = Query(None, alias="status"),
    priority: TaskPriority | None = Query(None),
    assignee_id: int | None = Query(None),
    sort_by: TaskSortField = Query(TaskSortField.CREATED_AT),
    order: SortOrder = Query(SortOrder.DESC),
    project: Project = Depends(project_guard("project:view")),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Search, filter, sort and paginate the tasks of a project."""
    filters = TaskFilters(search=search, status=status_filter, priority=priority, assignee_id=assignee_id,
                          sort_by=sort_by, order=order)
    tasks, total = task_service.list_tasks(db, project, filters, PaginationParams(page=page, page_size=page_size))
    return PaginatedResponse(
        data=[task_service.to_response(t, user) for t in tasks],
        meta=PaginationMeta.build(page, page_size, total),
    )


@router.post(
    "/projects/{project_id}/tasks",
    response_model=DataResponse[TaskResponse],
    status_code=status.HTTP_201_CREATED,
    responses=ERRORS,
)
def create_task(
    payload: TaskCreate,
    project: Project = Depends(project_guard("task:create")),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    task = task_service.create_task(db, project, user, payload)
    return DataResponse(data=task_service.to_response(task, user))


@router.get("/tasks/{task_id}", response_model=DataResponse[TaskResponse], responses=ERRORS)
def get_task(task: Task = Depends(task_guard("task:view")), user: User = Depends(get_current_user)):
    return DataResponse(data=task_service.to_response(task, user))


@router.patch("/tasks/{task_id}", response_model=DataResponse[TaskResponse], responses=ERRORS)
def update_task(
    payload: TaskUpdate,
    task: Task = Depends(task_guard("task:update")),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    task = task_service.update_task(db, task, user, payload)
    return DataResponse(data=task_service.to_response(task, user))


@router.delete("/tasks/{task_id}", status_code=status.HTTP_204_NO_CONTENT, responses=ERRORS)
def delete_task(
    task: Task = Depends(task_guard("task:delete")),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    task_service.delete_task(db, task, user)
