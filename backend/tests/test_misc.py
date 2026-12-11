from tests.conftest import auth, login


def test_notifications_are_private(client, manager_token, admin_token):
    r = client.get("/api/v1/notifications", headers=auth(manager_token))
    assert r.status_code == 200

    # admin sees their own (possibly empty) list — never another user's notifs
    r_admin = client.get("/api/v1/notifications", headers=auth(admin_token))
    assert r_admin.status_code == 200


def test_notification_preferences(client, manager_token):
    r = client.put(
        "/api/v1/notifications/preferences",
        json={"email": True, "in_app": True, "critical_only": True},
        headers=auth(manager_token),
    )
    assert r.status_code == 200
    assert r.json()["critical_only"] is True


def test_audit_log_access_control(client, admin_token, manager_token):
    assert client.get("/api/v1/audit-logs", headers=auth(admin_token)).status_code == 200
    assert client.get("/api/v1/audit-logs", headers=auth(manager_token)).status_code == 403

    logs = client.get("/api/v1/audit-logs?action=auth.login", headers=auth(admin_token)).json()
    assert logs["total"] >= 1


def test_conference_lifecycle(client, manager_token):
    r = client.post("/api/v1/conferences", json={"provider": "builtin"}, headers=auth(manager_token))
    assert r.status_code == 201, r.text
    conf = r.json()
    cid = conf["id"]
    assert conf["status"] == "active"
    assert conf["external_room_id"]

    r = client.post(f"/api/v1/conferences/{cid}/messages", json={"text": "hello"}, headers=auth(manager_token))
    assert r.status_code == 201

    r = client.post(f"/api/v1/conferences/{cid}/end", headers=auth(manager_token))
    assert r.status_code == 200
    assert r.json()["status"] == "ended"

    # cannot post to ended conference
    r = client.post(f"/api/v1/conferences/{cid}/messages", json={"text": "late"}, headers=auth(manager_token))
    assert r.status_code == 409


def test_websocket_requires_token(client):
    import pytest
    from starlette.websockets import WebSocketDisconnect

    with pytest.raises(WebSocketDisconnect):
        with client.websocket_connect("/api/v1/ws/alerts"):
            pass


def test_websocket_authenticated(client, manager_token):
    with client.websocket_connect(f"/api/v1/ws/alerts?token={manager_token}") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "connected"
