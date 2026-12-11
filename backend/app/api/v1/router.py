from fastapi import APIRouter

from app.api.v1.endpoints import (
    alerts,
    analytics,
    audit_logs,
    auth,
    cameras,
    conferences,
    detections,
    files,
    incidents,
    notifications,
    rules,
    sites,
    uploads,
    users,
    ws,
    zones,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(sites.router)
api_router.include_router(cameras.router)
api_router.include_router(incidents.router)
api_router.include_router(alerts.router)
api_router.include_router(detections.router)
api_router.include_router(rules.router)
api_router.include_router(zones.router)
api_router.include_router(analytics.router)
api_router.include_router(notifications.router)
api_router.include_router(audit_logs.router)
api_router.include_router(conferences.router)
api_router.include_router(uploads.router)
api_router.include_router(files.router)
api_router.include_router(ws.router)
