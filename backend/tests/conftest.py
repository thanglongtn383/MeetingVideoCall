import os
from pathlib import Path

import pytest

TEST_DB_PATH = Path(__file__).resolve().parent / "test_meeting.db"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["ALLOW_SELF_REGISTER"] = "true"

from fastapi.testclient import TestClient

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import User
from app.ratelimit import login_limiter
from app.security import hash_password

PASSWORD = "matkhau123"


def _auth_info(body: dict, username: str, password: str) -> dict:
    return {
        "id": body["user"]["id"],
        "username": username,
        "password": password,
        "token": body["access_token"],
        "headers": {"Authorization": f"Bearer {body['access_token']}"},
    }


@pytest.fixture(scope="session", autouse=True)
def _remove_test_database_file():
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture(autouse=True)
def fresh_database():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    login_limiter._failures.clear()
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_user(client):
    def _make(username: str, display_name: str | None = None, password: str = PASSWORD) -> dict:
        response = client.post(
            "/api/auth/register",
            json={
                "username": username,
                "display_name": display_name or username.title(),
                "password": password,
            },
        )
        assert response.status_code == 201, response.text
        return _auth_info(response.json(), username, password)

    return _make


@pytest.fixture
def make_admin(client):
    def _make(username: str = "admin", password: str = PASSWORD) -> dict:
        with SessionLocal() as db:
            db.add(
                User(
                    username=username,
                    display_name="Quản trị viên",
                    password_hash=hash_password(password),
                    is_admin=True,
                )
            )
            db.commit()
        response = client.post("/api/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text
        return _auth_info(response.json(), username, password)

    return _make
