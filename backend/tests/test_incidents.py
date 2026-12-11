from tests.conftest import auth


def _create_incident(client, token, **overrides):
    payload = {
        "incident_type": "PPE Violation - No Helmet",
        "severity": "high",
        "description": "pytest incident",
    }
    payload.update(overrides)
    r = client.post("/api/v1/incidents", json=payload, headers=auth(token))
    assert r.status_code == 201, r.text
    return r.json()


def test_incident_crud_and_status_flow(client, manager_token):
    inc = _create_incident(client, manager_token)
    iid = inc["id"]
    assert inc["status"] == "new"

    # acknowledge
    r = client.patch(f"/api/v1/incidents/{iid}/status", json={"status": "acknowledged"}, headers=auth(manager_token))
    assert r.status_code == 200 and r.json()["status"] == "acknowledged"
    assert r.json()["acknowledged_at"] is not None

    # invalid status rejected
    r = client.patch(f"/api/v1/incidents/{iid}/status", json={"status": "bogus"}, headers=auth(manager_token))
    assert r.status_code in (400, 422)

    # resolve
    r = client.patch(f"/api/v1/incidents/{iid}/status", json={"status": "resolved"}, headers=auth(manager_token))
    assert r.json()["status"] == "resolved"
    assert r.json()["resolved_at"] is not None

    # history records the transitions
    r = client.get(f"/api/v1/incidents/{iid}/history", headers=auth(manager_token))
    assert r.status_code == 200
    actions = [e["action"] for e in r.json()]
    assert "incidents.status_change" in actions


def test_incident_list_filters(client, manager_token):
    _create_incident(client, manager_token, severity="critical", description="filter-me-critical")
    r = client.get("/api/v1/incidents?severity=critical&q=filter-me", headers=auth(manager_token))
    assert r.status_code == 200
    body = r.json()
    assert body["total"] >= 1
    assert all(i["severity"] == "critical" for i in body["items"])

    r = client.get("/api/v1/incidents?status=open", headers=auth(manager_token))
    assert all(i["status"] == "new" for i in r.json()["items"])


def test_incident_assign_and_comment(client, admin_token, manager_token):
    inc = _create_incident(client, manager_token)
    iid = inc["id"]

    users = client.get("/api/v1/users", headers=auth(admin_token)).json()["items"]
    target = next(u for u in users if u["email"] == "supervisor@hazardsense.io")

    r = client.patch(f"/api/v1/incidents/{iid}/assign", json={"user_id": target["id"]}, headers=auth(manager_token))
    assert r.status_code == 200
    assert r.json()["assigned_to"] == target["id"]
    assert r.json()["assignee_name"] == "Omar Al-Zahrani"

    r = client.post(f"/api/v1/incidents/{iid}/comments", json={"comment": "Investigating now"}, headers=auth(manager_token))
    assert r.status_code == 201
    comments = client.get(f"/api/v1/incidents/{iid}/comments", headers=auth(manager_token)).json()
    assert any(c["comment"] == "Investigating now" for c in comments)


def test_incident_export_csv(client, admin_token):
    r = client.get("/api/v1/incidents/export", headers=auth(admin_token))
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "id,type,severity" in r.text.splitlines()[0]


def test_incident_404(client, manager_token):
    assert client.get("/api/v1/incidents/NOPE", headers=auth(manager_token)).status_code == 404


def test_analyst_cannot_create_incident(client, auditor_token):
    r = client.post(
        "/api/v1/incidents",
        json={"incident_type": "x", "severity": "low"},
        headers=auth(auditor_token),
    )
    assert r.status_code == 403


def test_auditor_can_read_incidents(client, auditor_token):
    r = client.get("/api/v1/incidents", headers=auth(auditor_token))
    assert r.status_code == 200
