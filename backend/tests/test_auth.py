from tests.conftest import auth, login


def test_login_success(client, admin_token):
    data = login(client, "admin@hazardsense.io")
    assert data["access_token"]
    assert data["refresh_token"]
    assert data["user"]["email"] == "admin@hazardsense.io"
    assert data["user"]["role"]["name"] == "System Administrator"


def test_login_wrong_password(client):
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@hazardsense.io", "password": "wrong"},
    )
    assert r.status_code == 401


def test_login_unknown_user(client):
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@hazardsense.io", "password": "x"},
    )
    assert r.status_code == 401


def test_me_requires_auth(client):
    assert client.get("/api/v1/auth/me").status_code == 401


def test_me(client, admin_token):
    r = client.get("/api/v1/auth/me", headers=auth(admin_token))
    assert r.status_code == 200
    assert r.json()["email"] == "admin@hazardsense.io"


def test_refresh_token(client):
    data = login(client, "manager@hazardsense.io")
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": data["refresh_token"]})
    assert r.status_code == 200
    assert r.json()["access_token"] != data["access_token"]


def test_refresh_token_reuse_rejected(client):
    data = login(client, "manager@hazardsense.io")
    rt = data["refresh_token"]
    client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    # rotated token must not be reusable
    r = client.post("/api/v1/auth/refresh", json={"refresh_token": rt})
    assert r.status_code == 401


def test_logout_revokes(client):
    data = login(client, "supervisor@hazardsense.io")
    r = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": data["refresh_token"]},
        headers=auth(data["access_token"]),
    )
    assert r.status_code == 204


def test_change_password(client):
    data = login(client, "executive@hazardsense.io")
    token = data["access_token"]
    r = client.post(
        "/api/v1/auth/change-password",
        json={"current_password": "wrong", "new_password": "NewPass123!"},
        headers=auth(token),
    )
    assert r.status_code == 400


def test_inactive_user_blocked(client, db_session):
    from app.models.user import User
    from app.core.security import hash_password
    from app.utils.pagination import new_id
    from tests.conftest import DEV_PASSWORD

    role = db_session.query(User).first().role
    u = User(
        id=new_id("USR"),
        full_name="Inactive User",
        email="inactive@test.io",
        hashed_password=hash_password(DEV_PASSWORD),
        role_id=role.id,
        is_active=False,
    )
    db_session.add(u)
    db_session.commit()
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@test.io", "password": DEV_PASSWORD},
    )
    assert r.status_code == 403
