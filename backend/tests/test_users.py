from tests.conftest import auth


def test_user_crud_permissions(client, admin_token, manager_token):
    # manager cannot create users
    r = client.post(
        "/api/v1/users",
        json={
            "full_name": "New User",
            "email": "newuser@test.io",
            "password": "password123",
            "role_id": client.get("/api/v1/users/roles", headers=auth(admin_token)).json()[0]["id"],
        },
        headers=auth(manager_token),
    )
    assert r.status_code == 403

    roles = client.get("/api/v1/users/roles", headers=auth(admin_token)).json()
    auditor = next(r for r in roles if r["name"] == "Auditor")

    r = client.post(
        "/api/v1/users",
        json={
            "full_name": "New User",
            "email": "newuser@test.io",
            "password": "password123",
            "role_id": auditor["id"],
        },
        headers=auth(admin_token),
    )
    assert r.status_code == 201, r.text
    uid = r.json()["id"]

    # duplicate email rejected
    r = client.post(
        "/api/v1/users",
        json={
            "full_name": "Dup",
            "email": "newuser@test.io",
            "password": "password123",
            "role_id": auditor["id"],
        },
        headers=auth(admin_token),
    )
    assert r.status_code == 409

    r = client.get(f"/api/v1/users/{uid}", headers=auth(admin_token))
    assert r.status_code == 200

    r = client.put(f"/api/v1/users/{uid}", json={"department": "QA"}, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["department"] == "QA"

    r = client.delete(f"/api/v1/users/{uid}", headers=auth(admin_token))
    assert r.status_code == 204
    # deactivated user can no longer log in
    r = client.post(
        "/api/v1/auth/login",
        json={"email": "newuser@test.io", "password": "password123"},
    )
    assert r.status_code == 403


def test_users_list_search(client, admin_token):
    r = client.get("/api/v1/users?q=hazardsense.io", headers=auth(admin_token))
    assert r.status_code == 200
    assert r.json()["total"] >= 1


def test_password_never_exposed(client, admin_token):
    r = client.get("/api/v1/users", headers=auth(admin_token))
    assert "hashed_password" not in r.text
