from tests.conftest import auth


def test_camera_crud(client, admin_token, manager_token):
    r = client.get("/api/v1/cameras", headers=auth(manager_token))
    assert r.status_code == 200
    cameras = r.json()["items"]
    assert len(cameras) >= 1
    cam_id = cameras[0]["id"]

    # stream_url must not be exposed
    assert "stream_url" not in cameras[0]

    r = client.post(
        "/api/v1/cameras",
        json={"name": "Test Cam", "area": "Bay 9", "camera_type": "webcam"},
        headers=auth(admin_token),
    )
    assert r.status_code == 201, r.text
    new_id = r.json()["id"]

    r = client.put(f"/api/v1/cameras/{new_id}", json={"location": "North wall"}, headers=auth(admin_token))
    assert r.json()["location"] == "North wall"

    # status check on webcam source reports online without fabricating RTSP
    r = client.get(f"/api/v1/cameras/{new_id}/status", headers=auth(manager_token))
    assert r.status_code == 200
    assert r.json()["status"] in {"online", "unknown", "offline"}

    r = client.delete(f"/api/v1/cameras/{new_id}", headers=auth(admin_token))
    assert r.status_code == 204


def test_auditor_cannot_modify_cameras(client, auditor_token, admin_token):
    cameras = client.get("/api/v1/cameras", headers=auth(auditor_token)).json()["items"]
    cam_id = cameras[0]["id"]
    r = client.put(f"/api/v1/cameras/{cam_id}", json={"name": "hacked"}, headers=auth(auditor_token))
    assert r.status_code == 403


def test_rules_and_zones_rbac(client, admin_token, auditor_token):
    r = client.post(
        "/api/v1/rules",
        json={"name": "Test Rule", "detection_type": "fire", "severity": "high"},
        headers=auth(admin_token),
    )
    assert r.status_code == 201
    rule_id = r.json()["id"]

    r = client.put(f"/api/v1/rules/{rule_id}", json={"is_active": False}, headers=auth(admin_token))
    assert r.status_code == 200 and r.json()["is_active"] is False

    r = client.delete(f"/api/v1/rules/{rule_id}", headers=auth(admin_token))
    assert r.status_code == 204

    # auditor read-only on rules
    assert client.get("/api/v1/rules", headers=auth(auditor_token)).status_code == 200
    assert (
        client.post(
            "/api/v1/rules",
            json={"name": "nope", "detection_type": "fire"},
            headers=auth(auditor_token),
        ).status_code
        == 403
    )

    r = client.post(
        "/api/v1/zones",
        json={"name": "Zone X", "polygon_coordinates": [{"x": 1, "y": 2}]},
        headers=auth(admin_token),
    )
    assert r.status_code == 201
    zid = r.json()["id"]
    r = client.put(f"/api/v1/zones/{zid}", json={"is_active": False}, headers=auth(admin_token))
    assert r.json()["is_active"] is False
    r = client.delete(f"/api/v1/zones/{zid}", headers=auth(admin_token))
    assert r.status_code == 204
