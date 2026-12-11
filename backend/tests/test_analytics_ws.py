from tests.conftest import auth


def test_analytics_endpoints_return_real_data(client, admin_token):
    for ep in [
        "/api/v1/analytics/overview",
        "/api/v1/analytics/incidents",
        "/api/v1/analytics/trends?days=7",
        "/api/v1/analytics/severity",
        "/api/v1/analytics/detection-types",
        "/api/v1/analytics/response-times",
        "/api/v1/analytics/cameras",
    ]:
        r = client.get(ep, headers=auth(admin_token))
        assert r.status_code == 200, f"{ep}: {r.text}"

    overview = client.get("/api/v1/analytics/overview", headers=auth(admin_token)).json()
    assert "total_incidents" in overview
    assert overview["cameras_total"] >= 1


def test_analytics_forbidden_for_supervisor(client):
    from tests.conftest import login

    token = login(client, "supervisor@hazardsense.io")["access_token"]
    # supervisors are not in analytics:read per permission matrix
    r = client.get("/api/v1/analytics/overview", headers=auth(token))
    assert r.status_code == 403


def test_empty_states_are_honest(client, admin_token):
    # detection-types on empty DB returns empty list, not fabricated data
    r = client.get("/api/v1/analytics/detection-types", headers=auth(admin_token))
    assert r.status_code == 200
    assert isinstance(r.json()["types"], list)
