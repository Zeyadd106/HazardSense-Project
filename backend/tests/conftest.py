import os
import tempfile

# Point the app at a throwaway SQLite DB before any app module is imported.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["SECRET_KEY"] = "test-secret-key"
os.environ["DEBUG"] = "false"
os.environ["AUTH_RATE_LIMIT_PER_MINUTE"] = "100000"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.core.database import SessionLocal, init_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import DEV_PASSWORD, seed_database  # noqa: E402


@pytest.fixture(scope="session")
def client():
    init_db()
    db = SessionLocal()
    seed_database(db)
    db.close()
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def login(client: TestClient, email: str, password: str = DEV_PASSWORD) -> dict:
    r = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture()
def admin_token(client):
    return login(client, "admin@hazardsense.io")["access_token"]


@pytest.fixture()
def manager_token(client):
    return login(client, "manager@hazardsense.io")["access_token"]


@pytest.fixture()
def auditor_token(client):
    return login(client, "auditor@hazardsense.io")["access_token"]


def auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
