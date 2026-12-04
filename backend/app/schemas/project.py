from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.project import ProjectStatus
from app.schemas.user import UserSummary


class ProjectCreate(BaseModel):
    name: str = Field(min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=5000)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Project name must be at least 2 characters")
        return value


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    status: ProjectStatus | None = None

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str | None) -> str | None:
        if value is None:
            raise ValueError("Project name cannot be null")
        value = value.strip()
        if len(value) < 2:
            raise ValueError("Project name must be at least 2 characters")
        return value


class ProjectPermissions(BaseModel):
    update: bool
    delete: bool
    add_member: bool
    view_activity: bool
    create_task: bool = False


class TaskCounts(BaseModel):
    total: int = 0
    todo: int = 0
    in_progress: int = 0
    completed: int = 0


class ProjectResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    status: ProjectStatus
    owner: UserSummary
    member_count: int
    task_counts: TaskCounts
    permissions: ProjectPermissions
    created_at: datetime
    updated_at: datetime


class MemberAdd(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.lower()


class MemberResponse(BaseModel):
    user: UserSummary
    is_owner: bool
    added_at: datetime


class ActivityResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    action: str
    task_id: int | None
    actor: UserSummary | None
    details: dict
    created_at: datetime
