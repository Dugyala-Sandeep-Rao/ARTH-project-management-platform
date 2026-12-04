"""Unit tests for the PBAC engine and the shipped policies.yaml (no database, no HTTP)."""

from datetime import date

import pytest

from app.authorization.engine import PolicyConfigError, PolicyEngine, evaluate_condition
from app.core.config import settings

OWNER, MEMBER, OTHER = 1, 2, 3


@pytest.fixture(scope="module")
def engine() -> PolicyEngine:
    return PolicyEngine.from_file(settings.policy_file)


def project(owner=OWNER, members=(OWNER, MEMBER)):
    return {"id": 10, "owner_id": owner, "member_ids": list(members)}


def task(**overrides):
    base = {
        "id": 99,
        "title": "Write spec",
        "description": "Details",
        "status": "todo",
        "priority": "high",
        "due_date": date(2030, 1, 1),
        "creator_id": MEMBER,
        "assignee_id": None,
        "project": project(),
    }
    return {**base, **overrides}


def allowed(engine, user_id, action, resource, context=None) -> bool:
    return engine.evaluate({"id": user_id}, action, resource, context).allowed


# ----------------------------------------------------------- project policies
class TestProjectPolicies:
    def test_visibility_requires_membership(self, engine):
        assert allowed(engine, OWNER, "project:view", project())
        assert allowed(engine, MEMBER, "project:view", project())
        assert not allowed(engine, OTHER, "project:view", project())

    @pytest.mark.parametrize("action", ["project:update", "project:delete", "project:add_member"])
    def test_owner_only_actions(self, engine, action):
        assert allowed(engine, OWNER, action, project())
        assert not allowed(engine, MEMBER, action, project())
        assert not allowed(engine, OTHER, action, project())

    def test_remove_member(self, engine):
        p = project(members=(OWNER, MEMBER, OTHER))
        assert allowed(engine, OWNER, "project:remove_member", p, {"target_user_id": MEMBER})
        assert allowed(engine, MEMBER, "project:remove_member", p, {"target_user_id": MEMBER})  # leave
        assert not allowed(engine, MEMBER, "project:remove_member", p, {"target_user_id": OTHER})
        assert not allowed(engine, OWNER, "project:remove_member", p, {"target_user_id": OWNER})


# -------------------------------------------------------------- task policies
class TestTaskPolicies:
    def test_creation_requires_membership(self, engine):
        assert allowed(engine, MEMBER, "task:create", project())
        assert not allowed(engine, OTHER, "task:create", project())

    def test_update_by_creator_or_assignee(self, engine):
        t = task(creator_id=MEMBER, assignee_id=OTHER, project=project(members=(OWNER, MEMBER, OTHER)))
        assert allowed(engine, MEMBER, "task:update", t)  # creator
        assert allowed(engine, OTHER, "task:update", t)  # assignee
        assert not allowed(engine, OWNER, "task:update", t)  # owner, but neither creator nor assignee

    def test_update_denied_when_unassigned_and_not_creator(self, engine):
        assert not allowed(engine, OWNER, "task:update", task(assignee_id=None))

    def test_update_denied_after_leaving_project(self, engine):
        t = task(creator_id=OTHER, project=project(members=(OWNER, MEMBER)))
        assert not allowed(engine, OTHER, "task:update", t)

    def test_delete_requires_todo_and_project_owner(self, engine):
        assert allowed(engine, OWNER, "task:delete", task(status="todo"))
        assert not allowed(engine, OWNER, "task:delete", task(status="in_progress"))
        assert not allowed(engine, OWNER, "task:delete", task(status="completed"))
        assert not allowed(engine, MEMBER, "task:delete", task(status="todo"))  # creator but not owner

    def test_completion_requires_assignee_and_required_fields(self, engine):
        assert allowed(engine, MEMBER, "task:complete", task(assignee_id=MEMBER))
        assert not allowed(engine, MEMBER, "task:complete", task(assignee_id=None))
        for field in ("description", "due_date", "title", "priority"):
            assert not allowed(engine, MEMBER, "task:complete", task(assignee_id=MEMBER, **{field: None}))
        assert not allowed(engine, MEMBER, "task:complete", task(assignee_id=MEMBER, description="   "))

    def test_enum_values_compare_with_yaml_literals(self, engine):
        from app.models.task import TaskStatus

        assert allowed(engine, OWNER, "task:delete", task(status=TaskStatus.TODO))
        assert not allowed(engine, OWNER, "task:delete", task(status=TaskStatus.IN_PROGRESS))


# --------------------------------------------------------------- engine itself
class TestEngine:
    def test_unknown_action_is_denied(self, engine):
        decision = engine.evaluate({"id": OWNER}, "project:launch_rocket", project())
        assert not decision.allowed
        assert "No policy" in decision.reason

    def test_denial_carries_policy_message(self, engine):
        decision = engine.evaluate({"id": OTHER}, "project:update", project())
        assert decision.reason == "Only the project owner can update this project."

    def test_operators(self):
        attrs = {"subject": {"id": 1, "tags": ["a"]}, "resource": {"x": None, "s": "hi"}, "context": {}}
        assert evaluate_condition({"eq": ["subject.id", 1]}, attrs)
        assert evaluate_condition({"ne": ["subject.id", 2]}, attrs)
        assert evaluate_condition({"in": ["a", "subject.tags"]}, attrs)
        assert evaluate_condition({"not_in": ["b", "subject.tags"]}, attrs)
        assert evaluate_condition({"absent": "resource.x"}, attrs)
        assert evaluate_condition({"present": "resource.s"}, attrs)
        assert evaluate_condition({"not": {"present": "resource.missing.deep"}}, attrs)
        assert evaluate_condition({"any": [False, {"eq": ["resource.s", "hi"]}]}, attrs)
        assert not evaluate_condition({"all": [True, False]}, attrs)
        assert evaluate_condition({"eq": [{"value": "subject.id"}, "subject.id"]}, attrs) is False

    def test_missing_reference_never_equals(self):
        attrs = {"subject": {"id": None}, "resource": {}, "context": {}}
        assert not evaluate_condition({"eq": ["subject.id", "resource.owner_id"]}, attrs)

    @pytest.mark.parametrize(
        "document",
        [
            {},
            {"policies": {"x:y": {"description": "no condition"}}},
            {"policies": {"x:y": {"condition": {"bogus": [1, 2]}}}},
            {"policies": {"x:y": {"condition": {"eq": [1]}}}},
            {"policies": {"x:y": {"condition": {"all": []}}}},
            {"policies": {"x:y": {"condition": {"eq": [1, 1], "ne": [1, 2]}}}},
        ],
    )
    def test_invalid_documents_fail_fast(self, document):
        with pytest.raises(PolicyConfigError):
            PolicyEngine.from_dict(document)

    def test_policies_are_configurable(self):
        custom = PolicyEngine.from_dict({"policies": {"project:delete": {"condition": False}}})
        assert not custom.evaluate({"id": OWNER}, "project:delete", project()).allowed
