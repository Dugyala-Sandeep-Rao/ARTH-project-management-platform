from datetime import date

from pydantic import BaseModel

from app.models.task import TaskPriority, TaskStatus


class DashboardStats(BaseModel):
    total_projects: int
    active_projects: int
    total_tasks: int
    completed_tasks: int
    pending_tasks: int
    in_progress_tasks: int
    overdue_tasks: int
    my_open_tasks: int
    completion_rate: float


class UpcomingTask(BaseModel):
    id: int
    title: str
    project_id: int
    project_name: str
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None


class DashboardResponse(BaseModel):
    stats: DashboardStats
    my_tasks: list[UpcomingTask]
