"""Shared fixtures.

Tests run against an in-memory SQLite database by default. Set
TEST_DATABASE_URL (as CI does) to run the very same suite against PostgreSQL.
"""

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from itertools import count

os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL", "sqlite://")
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("SECRET_KEY", "test-secret-key-that-is-long-enough-for-hs256")
os.environ.setdefault("LOG_LEVEL", "WARNING")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.database.connection import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

API = "/api/v1"
_ids = count(1)


@pytest.fixture(autouse=True)
def _database() -> Iterator[None]:
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def client() -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@dataclass
class AuthUser:
    id: int
    name: str
    email: str
    headers: dict[str, str]
    refresh_token: str


@pytest.fixture
def make_user(client: TestClient) -> Callable[..., AuthUser]:
    def _make(name: str | None = None) -> AuthUser:
        n = next(_ids)
        name = name or f"User {n}"
        email = f"user{n}@example.com"
        res = client.post(f"{API}/auth/register", json={"name": name, "email": email, "password": "Password123"})
        assert res.status_code == 201, res.text
        data = res.json()["data"]
        return AuthUser(
            id=data["user"]["id"],
            name=name,
            email=email,
            headers={"Authorization": f"Bearer {data['access_token']}"},
            refresh_token=data["refresh_token"],
        )

    return _make


@pytest.fixture
def owner(make_user) -> AuthUser:
    return make_user("Owner")


@pytest.fixture
def member(make_user) -> AuthUser:
    return make_user("Member")


@pytest.fixture
def outsider(make_user) -> AuthUser:
    return make_user("Outsider")


@pytest.fixture
def project(client: TestClient, owner: AuthUser, member: AuthUser) -> dict:
    """A project owned by `owner` with `member` added."""
    res = client.post(f"{API}/projects", json={"name": "Apollo", "description": "Moon landing"}, headers=owner.headers)
    assert res.status_code == 201, res.text
    proj = res.json()["data"]
    res = client.post(f"{API}/projects/{proj['id']}/members", json={"email": member.email}, headers=owner.headers)
    assert res.status_code == 201, res.text
    return proj


@pytest.fixture
def create_task(client: TestClient, project: dict) -> Callable[..., dict]:
    def _create(user: AuthUser, **fields) -> dict:
        payload = {"title": "A task", **fields}
        res = client.post(f"{API}/projects/{project['id']}/tasks", json=payload, headers=user.headers)
        assert res.status_code == 201, res.text
        return res.json()["data"]

    return _create
