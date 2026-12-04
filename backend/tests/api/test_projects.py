from tests.conftest import API


def test_create_project_makes_creator_owner_and_member(client, owner):
    res = client.post(f"{API}/projects", json={"name": "  Gemini  ", "description": "d"}, headers=owner.headers)
    assert res.status_code == 201
    data = res.json()["data"]
    assert data["name"] == "Gemini"
    assert data["owner"]["id"] == owner.id
    assert data["member_count"] == 1
    assert data["status"] == "active"
    assert data["permissions"] == {
        "update": True, "delete": True, "add_member": True, "view_activity": True, "create_task": True,
    }


def test_create_project_validation(client, owner):
    res = client.post(f"{API}/projects", json={"name": " "}, headers=owner.headers)
    assert res.status_code == 422


def test_project_visibility_policy(client, project, owner, member, outsider):
    url = f"{API}/projects/{project['id']}"
    assert client.get(url, headers=owner.headers).status_code == 200
    assert client.get(url, headers=member.headers).status_code == 200

    res = client.get(url, headers=outsider.headers)
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "policy_denied"
    assert res.json()["error"]["details"]["action"] == "project:view"


def test_list_only_shows_member_projects(client, project, owner, member, outsider):
    client.post(f"{API}/projects", json={"name": "Secret"}, headers=outsider.headers)

    names = [p["name"] for p in client.get(f"{API}/projects", headers=member.headers).json()["data"]]
    assert names == ["Apollo"]
    names = [p["name"] for p in client.get(f"{API}/projects", headers=outsider.headers).json()["data"]]
    assert names == ["Secret"]


def test_member_permissions_are_reported(client, project, member):
    perms = client.get(f"{API}/projects/{project['id']}", headers=member.headers).json()["data"]["permissions"]
    assert perms == {"update": False, "delete": False, "add_member": False, "view_activity": True, "create_task": True}


def test_only_owner_can_update(client, project, owner, member):
    url = f"{API}/projects/{project['id']}"
    assert client.patch(url, json={"name": "Hijacked"}, headers=member.headers).status_code == 403

    res = client.patch(url, json={"name": "Apollo 11", "status": "archived"}, headers=owner.headers)
    assert res.status_code == 200
    assert res.json()["data"]["name"] == "Apollo 11"
    assert res.json()["data"]["status"] == "archived"


def test_update_rejects_null_name(client, project, owner):
    res = client.patch(f"{API}/projects/{project['id']}", json={"name": None}, headers=owner.headers)
    assert res.status_code == 422


def test_only_owner_can_delete_and_delete_cascades(client, project, owner, member, create_task):
    task = create_task(member, title="t")
    url = f"{API}/projects/{project['id']}"
    assert client.delete(url, headers=member.headers).status_code == 403
    assert client.delete(url, headers=owner.headers).status_code == 204
    assert client.get(url, headers=owner.headers).status_code == 404
    assert client.get(f"{API}/tasks/{task['id']}", headers=owner.headers).status_code == 404


def test_missing_project_is_404(client, owner):
    res = client.get(f"{API}/projects/999999", headers=owner.headers)
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "not_found"


def test_project_search_status_filter_and_pagination(client, owner):
    for i in range(7):
        client.post(f"{API}/projects", json={"name": f"Alpha {i}"}, headers=owner.headers)
    beta = {"name": "Beta", "description": "contains alpha keyword"}
    client.post(f"{API}/projects", json=beta, headers=owner.headers)

    res = client.get(f"{API}/projects", params={"search": "alpha", "page_size": 5}, headers=owner.headers).json()
    assert res["meta"] == {"page": 1, "page_size": 5, "total": 8, "pages": 2}
    assert len(res["data"]) == 5

    page2 = client.get(f"{API}/projects", params={"search": "alpha", "page_size": 5, "page": 2}, headers=owner.headers)
    assert len(page2.json()["data"]) == 3

    beta_id = next(p["id"] for p in res["data"] + page2.json()["data"] if p["name"] == "Beta")
    client.patch(f"{API}/projects/{beta_id}", json={"status": "archived"}, headers=owner.headers)
    archived = client.get(f"{API}/projects", params={"status": "archived"}, headers=owner.headers).json()
    assert [p["name"] for p in archived["data"]] == ["Beta"]


# ------------------------------------------------------------------ members
def test_add_and_list_members(client, project, owner, member):
    res = client.get(f"{API}/projects/{project['id']}/members", headers=member.headers)
    assert res.status_code == 200
    members = res.json()["data"]
    assert [(m["user"]["id"], m["is_owner"]) for m in members] == [(owner.id, True), (member.id, False)]


def test_only_owner_can_add_members(client, project, member, outsider):
    res = client.post(f"{API}/projects/{project['id']}/members", json={"email": outsider.email}, headers=member.headers)
    assert res.status_code == 403


def test_add_member_errors(client, project, owner, member):
    url = f"{API}/projects/{project['id']}/members"
    assert client.post(url, json={"email": member.email}, headers=owner.headers).status_code == 409
    res = client.post(url, json={"email": "ghost@example.com"}, headers=owner.headers)
    assert res.status_code == 404
    assert res.json()["error"]["code"] == "user_not_found"


def test_owner_removes_member_and_open_tasks_are_unassigned(client, project, owner, member, create_task):
    task = create_task(owner, assignee_id=member.id)
    res = client.delete(f"{API}/projects/{project['id']}/members/{member.id}", headers=owner.headers)
    assert res.status_code == 204
    assert client.get(f"{API}/projects/{project['id']}", headers=member.headers).status_code == 403
    assert client.get(f"{API}/tasks/{task['id']}", headers=owner.headers).json()["data"]["assignee"] is None


def test_member_can_leave_but_not_remove_others(client, project, owner, member, make_user):
    third = make_user()
    client.post(f"{API}/projects/{project['id']}/members", json={"email": third.email}, headers=owner.headers)

    url = f"{API}/projects/{project['id']}/members"
    assert client.delete(f"{url}/{third.id}", headers=member.headers).status_code == 403
    assert client.delete(f"{url}/{member.id}", headers=member.headers).status_code == 204


def test_owner_cannot_be_removed(client, project, owner):
    res = client.delete(f"{API}/projects/{project['id']}/members/{owner.id}", headers=owner.headers)
    assert res.status_code == 403


def test_activity_timeline(client, project, owner, member, outsider):
    url = f"{API}/projects/{project['id']}/activity"
    res = client.get(url, headers=member.headers)
    assert res.status_code == 200
    actions = [a["action"] for a in res.json()["data"]]
    assert actions == ["member_added", "project_created"]
    assert client.get(url, headers=outsider.headers).status_code == 403
