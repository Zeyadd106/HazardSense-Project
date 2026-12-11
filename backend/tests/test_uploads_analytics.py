import io

from tests.conftest import auth


def _tiny_mp4_like_bytes() -> bytes:
    # Minimal valid-ish payload; OpenCV will likely fail to decode — that's fine,
    # we mainly test upload validation, storage, and status reporting.
    return b"\x00" * 2048


def test_video_upload_validation(client, manager_token):
    # bad extension rejected
    r = client.post(
        "/api/v1/uploads/videos",
        files={"file": ("evil.exe", b"MZ", "application/octet-stream")},
        headers=auth(manager_token),
    )
    assert r.status_code == 400

    # oversized rejected
    big = b"0" * (201 * 1024 * 1024)
    r = client.post(
        "/api/v1/uploads/videos",
        files={"file": ("big.mp4", big, "video/mp4")},
        headers=auth(manager_token),
    )
    assert r.status_code == 400


def test_video_upload_and_status(client, manager_token):
    r = client.post(
        "/api/v1/uploads/videos",
        files={"file": ("clip.mp4", _tiny_mp4_like_bytes(), "video/mp4")},
        data={"run_analysis": "false"},
        headers=auth(manager_token),
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["status"] == "uploaded"
    assert body["original_filename"] == "clip.mp4"

    # processing without a configured model reports honestly
    r = client.post(f"/api/v1/uploads/{body['id']}/process", headers=auth(manager_token))
    assert r.status_code == 200
    assert r.json()["status"] in {"model_not_configured", "failed", "completed"}

    # file endpoint requires auth
    assert client.get(f"/api/v1/uploads/{body['id']}/file").status_code == 401
    r = client.get(f"/api/v1/uploads/{body['id']}/file", headers=auth(manager_token))
    assert r.status_code == 200


def test_uploads_list(client, manager_token):
    r = client.get("/api/v1/uploads", headers=auth(manager_token))
    assert r.status_code == 200
    assert r.json()["total"] >= 1
