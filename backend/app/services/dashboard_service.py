"""Aggregated statistics for the dashboard (all scoped to the user's projects)."""

from datetime import date

from sqlalchemy import func, nulls_last, select
from sqlalchemy.orm import Session

from app.models.project import Project, ProjectStatus
from app.models.task import Task, TaskStatus
from app.models.user import User
from app.schemas.dashboard import DashboardResponse, DashboardStats, UpcomingTask
from app.services.project_service import member_project_ids


def get_dashboard(db: Session, user: User) -> DashboardResponse:
    my_projects = member_project_ids(user.id)

    project_rows = db.execute(
        select(Project.status, func.count()).where(Project.id.in_(my_projects)).group_by(Project.status)
    ).all()
    projects_by_status = {ProjectStatus(status): count for status, count in project_rows}

    task_rows = db.execute(
        select(Task.status, func.count()).where(Task.project_id.in_(my_projects)).group_by(Task.status)
    ).all()
    tasks_by_status = {TaskStatus(status): count for status, count in task_rows}

    overdue = db.scalar(
        select(func.count()).select_from(Task).where(
            Task.project_id.in_(my_projects),
            Task.status != TaskStatus.COMPLETED,
            Task.due_date < date.today(),
        )
    ) or 0

    open_assigned = select(Task).where(
        Task.project_id.in_(my_projects), Task.assignee_id == user.id, Task.status != TaskStatus.COMPLETED
    )
    my_open = db.scalar(select(func.count()).select_from(open_assigned.subquery())) or 0

    total_tasks = sum(tasks_by_status.values())
    completed = tasks_by_status.get(TaskStatus.COMPLETED, 0)

    stats = DashboardStats(
        total_projects=sum(projects_by_status.values()),
        active_projects=projects_by_status.get(ProjectStatus.ACTIVE, 0),
        total_tasks=total_tasks,
        completed_tasks=completed,
        pending_tasks=total_tasks - completed,
        in_progress_tasks=tasks_by_status.get(TaskStatus.IN_PROGRESS, 0),
        overdue_tasks=overdue,
        my_open_tasks=my_open,
        completion_rate=round(completed / total_tasks * 100, 1) if total_tasks else 0.0,
    )

    rows = db.execute(
        select(Task.id, Task.title, Task.project_id, Project.name, Task.status, Task.priority, Task.due_date)
        .join(Project, Project.id == Task.project_id)
        .where(Task.id.in_(select(open_assigned.subquery().c.id)))
        .order_by(nulls_last(Task.due_date.asc()), Task.id.desc())
        .limit(8)
    ).all()
    my_tasks = [
        UpcomingTask(id=r[0], title=r[1], project_id=r[2], project_name=r[3], status=r[4], priority=r[5],
                     due_date=r[6])
        for r in rows
    ]
    return DashboardResponse(stats=stats, my_tasks=my_tasks)
