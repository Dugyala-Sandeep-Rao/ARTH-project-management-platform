"""Activity timeline / audit log."""

from datetime import date, datetime
from enum import Enum
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.activity import ActivityLog
from app.schemas.common import PaginationParams


def _jsonable(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def record(
    db: Session,
    *,
    project_id: int,
    actor_id: int | None,
    action: str,
    task_id: int | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    """Add an activity entry to the current transaction (the caller commits)."""
    clean = {k: _jsonable(v) for k, v in (details or {}).items()}
    db.add(ActivityLog(project_id=project_id, actor_id=actor_id, action=action, task_id=task_id, details=clean))


def diff(before: dict[str, Any], after: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        key: {"from": _jsonable(before.get(key)), "to": _jsonable(value)}
        for key, value in after.items()
        if _jsonable(before.get(key)) != _jsonable(value)
    }


def list_for_project(db: Session, project_id: int, pagination: PaginationParams) -> tuple[list[ActivityLog], int]:
    base = select(ActivityLog).where(ActivityLog.project_id == project_id)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
        .offset(pagination.offset)
        .limit(pagination.page_size)
    ).all()
    return list(rows), total
