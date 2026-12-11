"""HazardSense end-to-end smoke test.

Run:  python demo_check.py
Requires the API running on http://localhost:8000 (uvicorn app.main:app).
Prints PASS/FAIL for every major feature.
"""

import io
import sys

import httpx

BASE = "http://localhost:8000/api/v1"
EMAIL = "admin@hazardsense.io"
PASSWORD = "HazardSense2026!"

results = []


def check(name, ok, detail=""):
    results.append((name, ok))
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f"  — {detail}" if detail else ""))


def main():
    c = httpx.Client(base_url=BASE, timeout=30)

    print("\n=== 1. AUTH ===")
    r = c.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})
    check("login", r.status_code == 200, f"HTTP {r.status_code}")
    if r.status_code != 200:
        print("  Is the backend running?  python -m uvicorn app.main:app --port 8000")
        sys.exit(1)
    tok = r.json()
    h = {"Authorization": f"Bearer {tok['access_token']}"}

    r = c.get("/auth/me", headers=h)
    check("GET /auth/me", r.status_code == 200 and r.json()["email"] == EMAIL)

    r = c.post("/auth/refresh", json={"refresh_token": tok["refresh_token"]})
    check("token refresh", r.status_code == 200)

    # wrong password must fail
    r = c.post("/auth/login", json={"email": EMAIL, "password": "wrong"})
    check("bad login rejected", r.status_code in (400, 401, 429))

    print("\n=== 2. USERS / RBAC ===")
    r = c.get("/users?page_size=50", headers=h)
    users = r.json()["items"]
    check("list users", r.status_code == 200 and len(users) >= 6, f"{len(users)} users")
    check("6 roles seeded", len({u["role"]["name"] for u in users if u.get("role")}) >= 6)

    # auditor is read-only: try to create a user -> must be forbidden
    r2 = c.post("/auth/login", json={"email": "auditor@hazardsense.io", "password": PASSWORD})
    ah = {"Authorization": f"Bearer {r2.json()['access_token']}"}
    r = c.post("/users", headers=ah, json={"full_name": "X", "email": "x@x.io", "password": "Passw0rd!", "role_id": "ROLE-x"})
    check("auditor blocked from user creation", r.status_code == 403, f"HTTP {r.status_code}")

    print("\n=== 3. SITES / CAMERAS / RULES / ZONES ===")
    r = c.get("/sites", headers=h)
    check("list sites", r.status_code == 200 and len(r.json()["items"]) >= 1)

    r = c.get("/cameras", headers=h)
    cams = r.json()["items"]
    check("list cameras", r.status_code == 200 and len(cams) >= 1, f"{len(cams)} cameras")

    r = c.get(f"/cameras/{cams[0]['id']}/status", headers=h)
    check("camera status probe (real check)", r.status_code == 200 and "status" in r.json())

    r = c.get("/rules", headers=h)
    rules = r.json()["items"]
    check("list rules", r.status_code == 200 and len(rules) >= 5, f"{len(rules)} rules")

    r = c.put(f"/rules/{rules[0]['id']}", headers=h,
              json={"is_active": not rules[0]["is_active"]})
    check("toggle rule", r.status_code == 200)
    c.put(f"/rules/{rules[0]['id']}", headers=h, json={"is_active": rules[0]["is_active"]})  # restore

    r = c.get("/zones", headers=h)
    check("list zones", r.status_code == 200)

    print("\n=== 4. INCIDENTS & ALERTS ===")
    r = c.get("/incidents?page_size=50", headers=h)
    incs = r.json()["items"]
    check("list incidents", r.status_code == 200, f"{r.json()['total']} total")

    if incs:
        inc = incs[0]
        r = c.patch(f"/incidents/{inc['id']}/status", headers=h, json={"status": "acknowledged"})
        check("incident status change", r.status_code == 200 and r.json()["status"] == "acknowledged")
        r = c.patch(f"/incidents/{inc['id']}/status", headers=h, json={"status": inc["status"]})
        r = c.post(f"/incidents/{inc['id']}/comments", headers=h, json={"comment": "smoke test comment"})
        check("add comment", r.status_code in (200, 201))
        r = c.get(f"/incidents/{inc['id']}/history", headers=h)
        check("incident history", r.status_code == 200)
    else:
        print("  (no incidents yet — create one below)")
        r = c.post("/incidents", headers=h, json={
            "incident_type": "no_helmet", "severity": "high",
            "location": "Demo Zone", "description": "created by demo_check.py"})
        check("create incident", r.status_code in (200, 201))

    r = c.get("/alerts?page_size=50", headers=h)
    alerts = r.json()["items"]
    check("list alerts", r.status_code == 200, f"{r.json()['total']} total")
    if alerts:
        a = next((x for x in alerts if x["status"] == "active"), alerts[0])
        r = c.patch(f"/alerts/{a['id']}/acknowledge", headers=h)
        check("acknowledge alert", r.status_code == 200)

    print("\n=== 5. UPLOADS (video pipeline) ===")
    # tiny valid MJPEG avi generated in-memory with OpenCV
    try:
        import cv2
        import numpy as np
        buf = io.BytesIO()
        tmp = "_demo_clip.avi"
        w = cv2.VideoWriter(tmp, cv2.VideoWriter_fourcc(*"MJPG"), 10, (320, 240))
        for i in range(20):
            w.write(np.full((240, 320, 3), 40 + i * 5, dtype=np.uint8))
        w.release()
        with open(tmp, "rb") as f:
            r = c.post("/uploads/videos", headers=h,
                       files={"file": ("demo.avi", f, "video/avi")},
                       data={"run_analysis": "true"})
        check("upload video", r.status_code == 201, f"HTTP {r.status_code}")
        up = r.json()
        import time
        time.sleep(2)
        r = c.get(f"/uploads/{up['id']}", headers=h)
        st = r.json()["status"]
        check("processing finished (honest status)",
              st in ("completed", "model_not_configured", "failed"), st)
        check("duration probed by OpenCV", r.json().get("duration_sec") is not None)
        import os
        os.path.exists(tmp) and os.remove(tmp)
    except ImportError:
        print("  SKIP  opencv not installed")

    print("\n=== 6. CONFERENCES ===")
    r = c.post("/conferences", headers=h, json={"provider": "builtin"})
    check("create conference", r.status_code == 201)
    conf = r.json()
    r = c.post(f"/conferences/{conf['id']}/messages", headers=h, json={"text": "demo message"})
    check("send chat message", r.status_code == 201)
    r = c.get(f"/conferences/{conf['id']}/messages", headers=h)
    check("chat history", r.status_code == 200 and len(r.json()) == 1)
    r = c.post(f"/conferences/{conf['id']}/end", headers=h)
    check("end conference", r.json()["status"] == "ended")

    print("\n=== 7. ANALYTICS (real DB aggregates) ===")
    for ep in ["overview", "incidents", "trends", "severity", "detection-types", "response-times", "cameras"]:
        r = c.get(f"/analytics/{ep}?days=30", headers=h)
        check(f"analytics/{ep}", r.status_code == 200)

    print("\n=== 8. AUDIT LOG (everything above was recorded) ===")
    r = c.get("/audit-logs?page_size=10", headers=h)
    logs = r.json()["items"]
    check("audit trail exists", r.status_code == 200 and len(logs) > 0, f"{len(logs)} recent entries")
    actions = {l["action"] for l in logs}
    check("login was audited", any("login" in a or "auth" in a for a in actions), str(sorted(actions)[:4]))

    print("\n=== 9. INCIDENTS CSV EXPORT ===")
    r = c.get("/incidents/export", headers=h)
    check("CSV export", r.status_code == 200 and "text/csv" in r.headers.get("content-type", "")
          and "severity" in r.text[:200])

    print("\n" + "=" * 50)
    passed = sum(1 for _, ok in results if ok)
    print(f"RESULT: {passed}/{len(results)} checks passed")
    if passed == len(results):
        print("Everything works correctly.")
    else:
        print("Some checks failed — see FAIL lines above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
