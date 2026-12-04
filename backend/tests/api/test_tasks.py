from datetime import date, timedelta

import pytest

from tests.conftest import API

COMPLETE_FIELDS = {"description": "All the details", "due_date": "2030-01-01", "priority": "high"}


# ----------------------------------------------------------------- creation
def test_member_can_create_task(client, project, member):
    res = client.post(
        f"{API}/projects/{project['id']}/tasks",
        json={"title": "  Design UI ", "priority": "high", "assignee_id": member.id, "due_date": "2030-05-01"},
        headers=member.headers,
    )
    assert res.status_code == 201
    task = res.json()["data"]
    assert task["title"] == "Design UI"
    assert task["status"] == "todo"
    assert task["creator"]["id"] == member.id
    assert task["assignee"]["id"] == member.id
    assert task["project_name"] == "Apollo"


def test_non_member_cannot_create_task(client, project, outsider):
    res = client.post(f"{API}/projects/{project['id']}/tasks", json={"title": "x"}, headers=outsider.headers)
    assert res.status_code == 403
    assert res.json()["error"]["details"]["action"] == "task:create"


def test_assignee_must_be_project_member(client, project, owner, outsider):
    res = client.post(
        f"{API}/projects/{project['id']}/tasks", json={"title": "x", "assignee_id": outsider.id}, headers=owner.headers
    )
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_assignee"


@pytest.mark.parametrize(
    "payload",
    [{"title": ""}, {"title": "x", "status": "done"}, {"title": "x", "priority": "urgent"}, {"title": "x" * 201},
     {"title": "x", "due_date": "not-a-date"}],
)
def test_task_validation(client, project, owner, payload):
    res = client.post(f"{API}/projects/{project['id']}/tasks", json=payload, headers=owner.headers)
    assert res.status_code == 422


# ------------------------------------------------------------------- viewing
def test_task_visibility(client, project, owner, outsider, create_task):
    task = create_task(owner)
    assert client.get(f"{API}/tasks/{task['id']}", headers=owner.headers).status_code == 200
    assert client.get(f"{API}/tasks/{task['id']}", headers=outsider.headers).status_code == 403
    assert client.get(f"{API}/projects/{project['id']}/tasks", headers=outsider.headers).status_code == 403
    assert client.get(f"{API}/tasks/123456", headers=owner.headers).status_code == 404


# ------------------------------------------------------------------- updates
def test_creator_and_assignee_can_update_others_cannot(client, project, owner, member, make_user, create_task):
    third = make_user()
    client.post(f"{API}/projects/{project['id']}/members", json={"email": third.email}, headers=owner.headers)
    task = create_task(member, assignee_id=third.id)
    url = f"{API}/tasks/{task['id']}"

    assert client.patch(url, json={"title": "by creator"}, headers=member.headers).status_code == 200
    assert client.patch(url, json={"title": "by assignee"}, headers=third.headers).status_code == 200

    # The project owner is neither creator nor assignee of this task.
    res = client.patch(url, json={"title": "by owner"}, headers=owner.headers)
    assert res.status_code == 403
    assert res.json()["error"]["details"]["action"] == "task:update"


def test_task_permissions_reflect_policies(client, project, owner, member, create_task):
    task = create_task(member)
    as_member = client.get(f"{API}/tasks/{task['id']}", headers=member.headers).json()["data"]["permissions"]
    as_owner = client.get(f"{API}/tasks/{task['id']}", headers=owner.headers).json()["data"]["permissions"]
    assert as_member == {"update": True, "delete": False, "complete": False}
    assert as_owner == {"update": False, "delete": True, "complete": False}


def test_partial_update_and_clearing_fields(client, project, owner, member, create_task):
    task = create_task(owner, description="desc", assignee_id=member.id)
    res = client.patch(f"{API}/tasks/{task['id']}", json={"assignee_id": None, "status": "in_progress"},
                       headers=owner.headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["assignee"] is None
    assert data["status"] == "in_progress"
    assert data["description"] == "desc"


def test_update_rejects_null_title_and_status(client, project, owner, create_task):
    task = create_task(owner)
    assert client.patch(f"{API}/tasks/{task['id']}", json={"title": None}, headers=owner.headers).status_code == 422
    assert client.patch(f"{API}/tasks/{task['id']}", json={"status": None}, headers=owner.headers).status_code == 422


# ---------------------------------------------------------------- completion
def test_cannot_complete_without_assignee(client, project, owner, create_task):
    task = create_task(owner, **COMPLETE_FIELDS)
    res = client.patch(f"{API}/tasks/{task['id']}", json={"status": "completed"}, headers=owner.headers)
    assert res.status_code == 403
    assert res.json()["error"]["details"]["action"] == "task:complete"


def test_cannot_complete_without_required_information(client, project, owner, member, create_task):
    task = create_task(owner, assignee_id=member.id)  # no description / due date
    res = client.patch(f"{API}/tasks/{task['id']}", json={"status": "completed"}, headers=owner.headers)
    assert res.status_code == 403


def test_complete_when_requirements_met(client, project, owner, member, create_task):
    task = create_task(owner, assignee_id=member.id, **COMPLETE_FIELDS)
    res = client.patch(f"{API}/tasks/{task['id']}", json={"status": "completed"}, headers=member.headers)
    assert res.status_code == 200
    data = res.json()["data"]
    assert data["status"] == "completed"
    assert data["completed_at"] is not None

    # Re-opening clears completed_at.
    res = client.patch(f"{API}/tasks/{task['id']}", json={"status": "in_progress"}, headers=member.headers)
    assert res.json()["data"]["completed_at"] is None


def test_complete_in_same_request_that_fills_requirements(client, project, owner, member, create_task):
    task = create_task(owner)
    res = client.patch(
        f"{API}/tasks/{task['id']}",
        json={"status": "completed", "assignee_id": member.id, **COMPLETE_FIELDS},
        headers=owner.headers,
    )
    assert res.status_code == 200


def test_cannot_remove_assignee_from_completed_task(client, project, owner, member, create_task):
    task = create_task(owner, assignee_id=member.id, status="completed", **COMPLETE_FIELDS)
    assert task["status"] == "completed"
    res = client.patch(f"{API}/tasks/{task['id']}", json={"assignee_id": None}, headers=owner.headers)
    assert res.status_code == 403


def test_cannot_create_completed_task_without_requirements(client, project, owner):
    res = client.post(f"{API}/projects/{project['id']}/tasks", json={"title": "x", "status": "completed"},
                      headers=owner.headers)
    assert res.status_code == 403


# ------------------------------------------------------------------ deletion
def test_delete_requires_owner_and_todo(client, project, owner, member, create_task):
    task = create_task(member)
    url = f"{API}/tasks/{task['id']}"
    assert client.delete(url, headers=member.headers).status_code == 403  # creator, not owner

    client.patch(url, json={"status": "in_progress"}, headers=member.headers)
    res = client.delete(url, headers=owner.headers)
    assert res.status_code == 403  # owner, but not Todo
    assert res.json()["error"]["details"]["action"] == "task:delete"

    client.patch(url, json={"status": "todo"}, headers=member.headers)
    assert client.delete(url, headers=owner.headers).status_code == 204
    assert client.get(url, headers=owner.headers).status_code == 404


# ------------------------------------------------- search, filter, paginate
@pytest.fixture
def seeded(client, project, owner, member, create_task):
    create_task(owner, title="Fix login bug", priority="high", description="auth flow")
    create_task(owner, title="Write docs", priority="low", status="in_progress", due_date="2030-01-03")
    create_task(owner, title="Refactor auth", priority="medium", assignee_id=member.id, due_date="2030-01-01")
    create_task(member, title="Design dashboard", priority="high", status="in_progress")
    for i in range(6):
        create_task(member, title=f"Chore {i}", priority="low")
    return project


def _titles(res):
    return [t["title"] for t in res.json()["data"]]


def test_search_matches_title_and_description(client, seeded, owner):
    res = client.get(f"{API}/projects/{seeded['id']}/tasks", params={"search": "AUTH"}, headers=owner.headers)
    assert sorted(_titles(res)) == ["Fix login bug", "Refactor auth"]


def test_filter_by_status_and_priority(client, seeded, owner):
    url = f"{API}/projects/{seeded['id']}/tasks"
    res = client.get(url, params={"status": "in_progress"}, headers=owner.headers)
    assert sorted(_titles(res)) == ["Design dashboard", "Write docs"]
    res = client.get(url, params={"priority": "high"}, headers=owner.headers)
    assert sorted(_titles(res)) == ["Design dashboard", "Fix login bug"]
    res = client.get(url, params={"priority": "high", "status": "todo"}, headers=owner.headers)
    assert _titles(res) == ["Fix login bug"]


def test_filter_by_assignee(client, seeded, owner, member):
    res = client.get(f"{API}/projects/{seeded['id']}/tasks", params={"assignee_id": member.id}, headers=owner.headers)
    assert _titles(res) == ["Refactor auth"]


def test_pagination(client, seeded, owner):
    url = f"{API}/projects/{seeded['id']}/tasks"
    first = client.get(url, params={"page_size": 4}, headers=owner.headers).json()
    assert first["meta"] == {"page": 1, "page_size": 4, "total": 10, "pages": 3}
    last = client.get(url, params={"page_size": 4, "page": 3}, headers=owner.headers).json()
    assert len(last["data"]) == 2
    ids = {t["id"] for p in (1, 2, 3)
           for t in client.get(url, params={"page_size": 4, "page": p}, headers=owner.headers).json()["data"]}
    assert len(ids) == 10  # no overlap or gaps between pages


def test_pagination_bounds(client, seeded, owner):
    url = f"{API}/projects/{seeded['id']}/tasks"
    assert client.get(url, params={"page": 0}, headers=owner.headers).status_code == 422
    assert client.get(url, params={"page_size": 101}, headers=owner.headers).status_code == 422


def test_sorting(client, seeded, owner):
    url = f"{API}/projects/{seeded['id']}/tasks"
    res = client.get(url, params={"sort_by": "due_date", "order": "asc", "page_size": 3}, headers=owner.headers)
    assert _titles(res)[:2] == ["Refactor auth", "Write docs"]  # nulls last
    res = client.get(url, params={"sort_by": "priority", "order": "desc", "page_size": 2}, headers=owner.headers)
    assert all(t["priority"] == "high" for t in res.json()["data"])


# ------------------------------------------------------- activity & dashboard
def test_task_changes_are_recorded(client, project, owner, member, create_task):
    task = create_task(owner, assignee_id=member.id)
    client.patch(f"{API}/tasks/{task['id']}", json={"status": "in_progress"}, headers=member.headers)
    entries = client.get(f"{API}/projects/{project['id']}/activity", headers=owner.headers).json()["data"]
    latest = entries[0]
    assert latest["action"] == "task_status_changed"
    assert latest["details"]["changes"] == {"status": {"from": "todo", "to": "in_progress"}}
    assert latest["actor"]["id"] == member.id


def test_dashboard_stats(client, project, owner, member, outsider, create_task):
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    create_task(owner, title="a")
    create_task(owner, title="b", status="in_progress", assignee_id=member.id, due_date=yesterday)
    create_task(owner, title="c", assignee_id=member.id, status="completed", **COMPLETE_FIELDS)
    client.post(f"{API}/projects", json={"name": "Second"}, headers=owner.headers)
    client.post(f"{API}/projects", json={"name": "Not mine"}, headers=outsider.headers)

    stats = client.get(f"{API}/dashboard", headers=owner.headers).json()["data"]["stats"]
    assert stats["total_projects"] == 2
    assert stats["active_projects"] == 2
    assert stats["total_tasks"] == 3
    assert stats["completed_tasks"] == 1
    assert stats["pending_tasks"] == 2
    assert stats["in_progress_tasks"] == 1
    assert stats["overdue_tasks"] == 1
    assert stats["completion_rate"] == 33.3

    member_view = client.get(f"{API}/dashboard", headers=member.headers).json()["data"]
    assert member_view["stats"]["total_projects"] == 1
    assert member_view["stats"]["my_open_tasks"] == 1
    assert [t["title"] for t in member_view["my_tasks"]] == ["b"]


def test_policies_endpoint(client, owner):
    res = client.get(f"{API}/policies", headers=owner.headers)
    assert res.status_code == 200
    actions = {p["action"] for p in res.json()["data"]}
    assert {"project:view", "task:update", "task:delete", "task:complete"} <= actions
