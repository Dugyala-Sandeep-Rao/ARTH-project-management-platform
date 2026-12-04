from tests.conftest import API


def register(client, email="ada@example.com", password="Password123", name="Ada Lovelace"):
    return client.post(f"{API}/auth/register", json={"name": name, "email": email, "password": password})


def test_register_returns_tokens_and_user(client):
    res = register(client)
    assert res.status_code == 201
    body = res.json()["data"]
    assert body["user"] == {"id": body["user"]["id"], "name": "Ada Lovelace", "email": "ada@example.com"}
    assert body["access_token"] and body["refresh_token"]
    assert body["token_type"] == "bearer"
    assert "hashed_password" not in body["user"]


def test_register_duplicate_email_is_conflict(client):
    register(client)
    res = register(client, email="ADA@example.com")
    assert res.status_code == 409
    assert res.json()["error"]["code"] == "email_taken"


def test_register_validates_input(client):
    res = register(client, email="not-an-email", password="short")
    assert res.status_code == 422
    error = res.json()["error"]
    assert error["code"] == "validation_error"
    fields = {d["field"] for d in error["details"]}
    assert {"email", "password"} <= fields


def test_password_needs_letters_and_digits(client):
    assert register(client, password="allletters").status_code == 422


def test_password_is_hashed(client):
    from sqlalchemy import select

    from app.database.connection import SessionLocal
    from app.models.user import User

    register(client)
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == "ada@example.com"))
        assert user.hashed_password != "Password123"
        assert user.hashed_password.startswith("$argon2")


def test_login_success_and_failure(client):
    register(client)
    ok = client.post(f"{API}/auth/login", json={"email": "ada@example.com", "password": "Password123"})
    assert ok.status_code == 200
    assert ok.json()["data"]["access_token"]

    bad = client.post(f"{API}/auth/login", json={"email": "ada@example.com", "password": "Wrong12345"})
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "invalid_credentials"

    unknown = client.post(f"{API}/auth/login", json={"email": "nobody@example.com", "password": "Password123"})
    assert unknown.status_code == 401
    assert unknown.json()["error"]["message"] == bad.json()["error"]["message"]  # no account enumeration


def test_protected_route_requires_valid_token(client):
    assert client.get(f"{API}/auth/me").status_code == 401
    assert client.get(f"{API}/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert client.get(f"{API}/projects").status_code == 401


def test_me_returns_current_user(client, make_user):
    user = make_user("Grace")
    res = client.get(f"{API}/auth/me", headers=user.headers)
    assert res.status_code == 200
    assert res.json()["data"]["email"] == user.email


def test_refresh_token_cannot_be_used_as_access_token(client, make_user):
    user = make_user()
    res = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {user.refresh_token}"})
    assert res.status_code == 401


def test_refresh_rotates_tokens(client, make_user):
    user = make_user()
    res = client.post(f"{API}/auth/refresh", json={"refresh_token": user.refresh_token})
    assert res.status_code == 200
    new = res.json()["data"]
    assert new["refresh_token"] != user.refresh_token
    assert client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {new['access_token']}"}).status_code == 200

    # The old refresh token was revoked by rotation.
    reuse = client.post(f"{API}/auth/refresh", json={"refresh_token": user.refresh_token})
    assert reuse.status_code == 401
    assert reuse.json()["error"]["code"] == "token_revoked"


def test_logout_revokes_access_and_refresh_tokens(client, make_user):
    user = make_user()
    res = client.post(f"{API}/auth/logout", json={"refresh_token": user.refresh_token}, headers=user.headers)
    assert res.status_code == 204

    after = client.get(f"{API}/auth/me", headers=user.headers)
    assert after.status_code == 401
    assert after.json()["error"]["code"] == "token_revoked"
    assert client.post(f"{API}/auth/refresh", json={"refresh_token": user.refresh_token}).status_code == 401


def test_expired_token_is_rejected(client, make_user):
    from datetime import UTC, datetime, timedelta

    import jwt

    from app.core.config import settings

    user = make_user()
    token = jwt.encode(
        {"sub": str(user.id), "jti": "x", "type": "access", "exp": datetime.now(UTC) - timedelta(minutes=1)},
        settings.secret_key,
        algorithm=settings.jwt_algorithm,
    )
    res = client.get(f"{API}/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert res.status_code == 401
    assert res.json()["error"]["code"] == "token_expired"


def test_health(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["database"] == "up"
