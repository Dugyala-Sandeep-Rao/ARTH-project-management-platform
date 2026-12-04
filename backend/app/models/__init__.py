"""Import every model so SQLAlchemy metadata (and Alembic) sees all tables."""

from app.models.activity import ActivityLog
from app.models.project import Project, ProjectMember, ProjectStatus
from app.models.task import Task, TaskPriority, TaskStatus
from app.models.token import RevokedToken
from app.models.user import User

__all__ = [
    "ActivityLog",
    "Project",
    "ProjectMember",
    "ProjectStatus",
    "RevokedToken",
    "Task",
    "TaskPriority",
    "TaskStatus",
    "User",
]
