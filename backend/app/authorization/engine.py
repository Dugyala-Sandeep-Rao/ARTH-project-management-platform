"""A small, dependency-free Policy-Based Access Control engine.

Policies are *data* (see ``policies.yaml``), not code. The engine:

* loads and validates the policy document once at start-up (fail fast on typos),
* evaluates a policy's condition tree against ``subject`` / ``resource`` /
  ``context`` attribute dictionaries,
* denies by default: an unknown action is never allowed.

The condition language is intentionally tiny and declarative - there is no
``eval`` and no way for a policy file to execute arbitrary code.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from app.core.logging import get_logger

logger = get_logger("app.authorization")

REFERENCE_ROOTS = ("subject", "resource", "context")
COMBINATORS = {"all", "any", "not"}
BINARY_OPERATORS = {"eq", "ne", "in", "not_in"}
UNARY_OPERATORS = {"present", "absent"}
ALL_OPERATORS = COMBINATORS | BINARY_OPERATORS | UNARY_OPERATORS


class PolicyConfigError(ValueError):
    """The policy document is malformed."""


@dataclass(frozen=True)
class Policy:
    action: str
    condition: Any
    description: str = ""
    message: str = "You are not allowed to perform this action."


@dataclass(frozen=True)
class Decision:
    allowed: bool
    action: str
    reason: str

    def __bool__(self) -> bool:
        return self.allowed


_MISSING = object()


def _resolve(operand: Any, attributes: Mapping[str, Any]) -> Any:
    """Turn an operand into a value.

    ``"subject.id"`` -> attributes["subject"]["id"]; anything else is a literal.
    ``{"value": x}`` forces ``x`` to be treated as a literal.
    """
    if isinstance(operand, dict) and set(operand) == {"value"}:
        return operand["value"]
    if isinstance(operand, str):
        root, _, path = operand.partition(".")
        if root in REFERENCE_ROOTS and path:
            current: Any = attributes.get(root)
            for part in path.split("."):
                if isinstance(current, Mapping):
                    current = current.get(part, _MISSING)
                else:
                    current = getattr(current, part, _MISSING)
                if current is _MISSING or current is None:
                    return None
            return current
    return operand


def _is_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if isinstance(value, (list, tuple, set, dict)):
        return len(value) > 0
    return True


def _normalise(value: Any) -> Any:
    """Compare enums by their value so YAML literals like ``todo`` match."""
    return getattr(value, "value", value)


def _as_collection(value: Any) -> list[Any]:
    if value is None:
        return []
    if isinstance(value, (list, tuple, set, frozenset)):
        return [_normalise(v) for v in value]
    return [_normalise(value)]


def evaluate_condition(condition: Any, attributes: Mapping[str, Any]) -> bool:
    if isinstance(condition, bool):
        return condition
    if not isinstance(condition, dict) or len(condition) != 1:
        raise PolicyConfigError(f"A condition must be a single-key mapping, got: {condition!r}")

    (operator, args), = condition.items()

    if operator == "all":
        return all(evaluate_condition(c, attributes) for c in args)
    if operator == "any":
        return any(evaluate_condition(c, attributes) for c in args)
    if operator == "not":
        return not evaluate_condition(args, attributes)
    if operator == "present":
        return _is_present(_resolve(args, attributes))
    if operator == "absent":
        return not _is_present(_resolve(args, attributes))

    left, right = (_resolve(a, attributes) for a in args)
    if operator == "eq":
        return left is not None and _normalise(left) == _normalise(right)
    if operator == "ne":
        return _normalise(left) != _normalise(right)
    if operator == "in":
        return left is not None and _normalise(left) in _as_collection(right)
    if operator == "not_in":
        return _normalise(left) not in _as_collection(right)

    raise PolicyConfigError(f"Unknown operator: {operator!r}")  # pragma: no cover - validated at load


def _validate_condition(condition: Any, where: str) -> None:
    if isinstance(condition, bool):
        return
    if not isinstance(condition, dict) or len(condition) != 1:
        raise PolicyConfigError(f"{where}: a condition must be a single-key mapping")
    (operator, args), = condition.items()
    if operator not in ALL_OPERATORS:
        raise PolicyConfigError(f"{where}: unknown operator {operator!r}")
    if operator in {"all", "any"}:
        if not isinstance(args, list) or not args:
            raise PolicyConfigError(f"{where}: '{operator}' expects a non-empty list")
        for i, child in enumerate(args):
            _validate_condition(child, f"{where}.{operator}[{i}]")
    elif operator == "not":
        _validate_condition(args, f"{where}.not")
    elif operator in BINARY_OPERATORS and (not isinstance(args, list) or len(args) != 2):
        raise PolicyConfigError(f"{where}: '{operator}' expects exactly two operands")


class PolicyEngine:
    def __init__(self, policies: Mapping[str, Policy]):
        self._policies = dict(policies)

    # ----------------------------------------------------------- loading
    @classmethod
    def from_dict(cls, document: Mapping[str, Any]) -> PolicyEngine:
        raw = document.get("policies")
        if not isinstance(raw, Mapping) or not raw:
            raise PolicyConfigError("Policy document must contain a non-empty 'policies' mapping")

        policies: dict[str, Policy] = {}
        for action, spec in raw.items():
            if not isinstance(spec, Mapping) or "condition" not in spec:
                raise PolicyConfigError(f"Policy '{action}' must define a 'condition'")
            _validate_condition(spec["condition"], action)
            policies[action] = Policy(
                action=action,
                condition=spec["condition"],
                description=str(spec.get("description", "")).strip(),
                message=str(spec.get("message", Policy.message)).strip(),
            )
        return cls(policies)

    @classmethod
    def from_file(cls, path: str | Path) -> PolicyEngine:
        with open(path, encoding="utf-8") as fh:
            document = yaml.safe_load(fh) or {}
        engine = cls.from_dict(document)
        logger.info("Loaded %d authorization policies from %s", len(engine._policies), path)
        return engine

    # -------------------------------------------------------- evaluation
    @property
    def actions(self) -> list[str]:
        return sorted(self._policies)

    def get_policy(self, action: str) -> Policy | None:
        return self._policies.get(action)

    def evaluate(
        self,
        subject: Mapping[str, Any],
        action: str,
        resource: Mapping[str, Any] | None = None,
        context: Mapping[str, Any] | None = None,
    ) -> Decision:
        policy = self._policies.get(action)
        if policy is None:
            return Decision(False, action, f"No policy defined for action '{action}'")

        attributes = {"subject": subject, "resource": resource or {}, "context": context or {}}
        allowed = evaluate_condition(policy.condition, attributes)
        return Decision(allowed, action, "granted" if allowed else policy.message)
