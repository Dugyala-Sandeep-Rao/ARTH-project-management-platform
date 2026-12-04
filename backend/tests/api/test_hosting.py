"""Single-service hosting: database URL normalisation and serving the built client."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings, settings
from app.main import create_app


@pytest.mark.parametrize(
    "url",
    ["postgres://u:p@host:5432/db", "postgresql://u:p@host:5432/db", "postgresql+psycopg://u:p@host:5432/db"],
)
def test_database_url_uses_psycopg_driver(url):
    assert Settings(database_url=url).database_url == "postgresql+psycopg://u:p@host:5432/db"


@pytest.fixture
def spa_client(tmp_path: Path, monkeypatch) -> TestClient:
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("<html>app</html>", encoding="utf-8")
    (tmp_path / "assets" / "app.js").write_text("console.log(1)", encoding="utf-8")
    (tmp_path.parent / "secret.txt").write_text("nope", encoding="utf-8")
    monkeypatch.setattr(settings, "frontend_dist", tmp_path)
    return TestClient(create_app())


def test_client_routes_fall_back_to_index(spa_client):
    for path in ("/", "/dashboard", "/projects/1"):
        response = spa_client.get(path)
        assert response.status_code == 200
        assert response.text == "<html>app</html>"


def test_static_assets_are_served(spa_client):
    assert spa_client.get("/assets/app.js").text == "console.log(1)"


def test_api_routes_still_win_and_unknown_api_paths_are_json_404(spa_client):
    assert spa_client.get("/health").json()["status"] == "healthy"
    response = spa_client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_path_traversal_is_not_served(spa_client):
    response = spa_client.get("/..%2Fsecret.txt")
    assert "nope" not in response.text
