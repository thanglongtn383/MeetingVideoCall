import os
from pathlib import Path

import pytest

TEST_DB_PATH = Path(__file__).resolve().parent / "test_meeting.db"

os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ["JWT_SECRET"] = "test-secret-key"
os.environ["ALLOW_SELF_REGISTER"] = "true"

from fastapi.testclient import TestClient

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import OrgUnit, User
from app.ratelimit import clear_all
from app.security import hash_password

PASSWORD = "matkhau123"
PHONE = "0901234567"


def _info(username: str, password: str, user_id: int, token: str | None) -> dict:
    return {
        "id": user_id,
        "username": username,
        "password": password,
        "token": token,
        "headers": {"Authorization": f"Bearer {token}"} if token else {},
    }


@pytest.fixture(scope="session", autouse=True)
def _remove_test_database_file():
    yield
    engine.dispose()
    if TEST_DB_PATH.exists():
        TEST_DB_PATH.unlink()


@pytest.fixture(autouse=True)
def fresh_database(tmp_path, monkeypatch):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        clear_all(db)
    monkeypatch.setattr(settings, "recordings_path", str(tmp_path / "recordings"))
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def make_unit():
    def _make(name: str, kind: str = "dept", parent_id: int | None = None) -> int:
        with SessionLocal() as db:
            unit = OrgUnit(name=name, kind=kind, parent_id=parent_id)
            db.add(unit)
            db.commit()
            db.refresh(unit)
            return unit.id

    return _make


@pytest.fixture
def unit(make_unit):
    return make_unit("Phòng Kế hoạch")


@pytest.fixture
def make_user(client, unit):
    def _make(
        username: str,
        display_name: str | None = None,
        password: str = PASSWORD,
        unit_id: int | None = None,
        phone: str = PHONE,
        is_unit_head: bool = False,
        approved: bool = True,
        login: bool = True,
    ) -> dict:
        with SessionLocal() as db:
            user = User(
                username=username,
                display_name=display_name or username.title(),
                password_hash=hash_password(password),
                phone=phone,
                unit_id=unit_id if unit_id is not None else unit,
                is_unit_head=is_unit_head,
                approval_status="approved" if approved else "pending",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            user_id = user.id
        token = None
        if login and approved:
            response = client.post("/api/auth/login", json={"username": username, "password": password})
            assert response.status_code == 200, response.text
            token = response.json()["access_token"]
        return _info(username, password, user_id, token)

    return _make


@pytest.fixture
def make_admin(client, unit):
    def _make(username: str = "admin", password: str = PASSWORD) -> dict:
        with SessionLocal() as db:
            user = User(
                username=username,
                display_name="Quản trị viên",
                password_hash=hash_password(password),
                phone=PHONE,
                unit_id=unit,
                is_admin=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            user_id = user.id
        response = client.post("/api/auth/login", json={"username": username, "password": password})
        assert response.status_code == 200, response.text
        return _info(username, password, user_id, response.json()["access_token"])

    return _make
