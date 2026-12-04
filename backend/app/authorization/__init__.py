"""The single entry point for authorization decisions.

    authorize(user, "task:update", task)          # raises PermissionDeniedError
    can(user, "project:delete", project)          # -> bool
    permissions_for(user, project, [...actions])  # -> {"update": True, ...}
"""

from collections.abc import Iterable, Mapping
from functools import lru_cache
from typing import Any

from app.authorization.attributes import resource_attributes, subject_attributes
from app.authorization.engine import Decision, PolicyEngine
from app.core.config import settings
from app.core.exceptions import PermissionDeniedError
from app.core.logging import get_logger
from app.models.user import User

logger = get_logger("app.authorization")


@lru_cache
def get_policy_engine() -> PolicyEngine:
    return PolicyEngine.from_file(settings.policy_file)


def decide(user: User, action: str, resource: Any = None, context: Mapping[str, Any] | None = None) -> Decision:
    return get_policy_engine().evaluate(subject_attributes(user), action, resource_attributes(resource), context)


def can(user: User, action: str, resource: Any = None, context: Mapping[str, Any] | None = None) -> bool:
    return decide(user, action, resource, context).allowed


def authorize(user: User, action: str, resource: Any = None, context: Mapping[str, Any] | None = None) -> None:
    decision = decide(user, action, resource, context)
    if not decision.allowed:
        resource_id = getattr(resource, "id", None) if not isinstance(resource, Mapping) else resource.get("id")
        logger.info("DENY user=%s action=%s resource_id=%s reason=%s", user.id, action, resource_id, decision.reason)
        raise PermissionDeniedError(decision.reason, details={"action": action}, code="policy_denied")


def permissions_for(user: User, resource: Any, actions: Iterable[str]) -> dict[str, bool]:
    """Evaluate several actions at once, e.g. to tell the UI which buttons to show."""
    engine = get_policy_engine()
    subject = subject_attributes(user)
    attributes = resource_attributes(resource)
    return {action.split(":", 1)[1]: engine.evaluate(subject, action, attributes).allowed for action in actions}


__all__ = ["authorize", "can", "decide", "get_policy_engine", "permissions_for"]
