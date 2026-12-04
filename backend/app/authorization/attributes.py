"""Attribute providers: turn domain objects into the plain dictionaries policies see.

Keeping this mapping in one place means policies never depend on ORM details,
and the engine stays a pure function that is trivial to unit test.
"""

from collections.abc import Mapping
from typing import Any

from app.models.project import Project
from app.models.task import Task
from app.models.user import User


def subject_attributes(user: User) -> dict[str, Any]:
    return {"id": user.id, "email": user.email}


def project_attributes(project: Project) -> dict[str, Any]:
    return {
        "id": project.id,
        "owner_id": project.owner_id,
        "status": project.status,
        "member_ids": project.member_ids,
    }


def task_attributes(task: Task) -> dict[str, Any]:
    return {
        "id": task.id,
        "project_id": task.project_id,
        "title": task.title,
        "description": task.description,
        "status": task.status,
        "priority": task.priority,
        "due_date": task.due_date,
        "creator_id": task.creator_id,
        "assignee_id": task.assignee_id,
        "project": project_attributes(task.project),
    }


def resource_attributes(resource: Any) -> Mapping[str, Any]:
    if resource is None:
        return {}
    if isinstance(resource, Mapping):
        return resource
    if isinstance(resource, Task):
        return task_attributes(resource)
    if isinstance(resource, Project):
        return project_attributes(resource)
    raise TypeError(f"No attribute provider registered for {type(resource).__name__}")
