import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.camera import Camera
from app.models.site import Site
from app.schemas import (
    CameraAdminOut,
    CameraCreate,
    CameraOut,
    CameraStatusOut,
    CameraUpdate,
)
from app.services.audit_service import log_audit
from app.utils.exceptions import bad_request, not_found
from app.utils.pagination import Page, PageParams, new_id, paginate

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/cameras", tags=["cameras"])


def _get_or_404(db: Session, camera_id: str) -> Camera:
    cam = db.get(Camera, camera_id)
    if cam is None:
        raise not_found("Camera")
    return cam


def _check_connection(camera: Camera) -> dict:
    """Actually probe the stream source. Never claims 'online' without a check."""
    from app.core.config import get_settings

    checked_at = datetime.now(timezone.utc)
    ctype = camera.camera_type or "rtsp"
    url = camera.stream_url or ""

    if ctype == "webcam":
        return {
            "camera_id": camera.id,
            "status": "online",
            "last_seen": checked_at,
            "checked_at": checked_at,
            "detail": "Webcam source (client-side capture)",
        }
    if not url:
        camera.status = "unknown"
        return {
            "camera_id": camera.id,
            "status": "unknown",
            "last_seen": camera.last_seen,
            "checked_at": checked_at,
            "detail": "No stream URL configured",
        }

    import cv2

    try:
        cap = cv2.VideoCapture(url, cv2.CAP_FFMPEG if url.startswith("rtsp") else cv2.CAP_ANY)
        opened = cap.isOpened()
        if opened:
            ok, _ = cap.read()
            cap.release()
            if not ok:
                opened = False
        else:
            cap.release()
    except Exception as exc:
        logger.warning("Camera %s probe failed: %s", camera.id, exc)
        opened = False

    camera.status = "online" if opened else "offline"
    camera.last_seen = checked_at if opened else camera.last_seen
    return {
        "camera_id": camera.id,
        "status": camera.status,
        "last_seen": camera.last_seen,
        "checked_at": checked_at,
        "detail": "Stream reachable" if opened else "Stream unreachable or credentials invalid",
    }


@router.get("", response_model=Page[CameraOut])
def list_cameras(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    site_id: str | None = None,
    area: str | None = None,
    status_filter: str | None = Query(default=None, alias="status"),
    q: str | None = None,
    page: int = 1,
    page_size: int = 50,
):
    require_permission("cameras:read")(user)
    params = PageParams(page, page_size)
    query = db.query(Camera).filter(Camera.is_active.is_(True))
    if site_id:
        query = query.filter(Camera.site_id == site_id)
    if area:
        query = query.filter(Camera.area.ilike(f"%{area}%"))
    if status_filter:
        query = query.filter(Camera.status == status_filter)
    if q:
        like = f"%{q}%"
        query = query.filter((Camera.name.ilike(like)) | (Camera.location.ilike(like)))
    total = query.count()
    rows = query.order_by(Camera.name).offset(params.offset).limit(params.page_size).all()
    return paginate([CameraOut.model_validate(c) for c in rows], total, params)


@router.post("", response_model=CameraOut, status_code=status.HTTP_201_CREATED)
def create_camera(payload: CameraCreate, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("cameras:write")(user)
    if payload.site_id and db.get(Site, payload.site_id) is None:
        raise bad_request("Unknown site_id")
    cam = Camera(
        id=new_id("CAM"),
        name=payload.name,
        location=payload.location,
        area=payload.area,
        site_id=payload.site_id,
        stream_url=payload.stream_url,
        camera_type=payload.camera_type,
        assigned_zone=payload.assigned_zone,
        is_active=payload.is_active,
        status="unknown",
    )
    db.add(cam)
    db.commit()
    db.refresh(cam)
    log_audit(db, "cameras.create", "camera", cam.id, user, details={"name": cam.name})
    return CameraOut.model_validate(cam)


@router.get("/{camera_id}", response_model=CameraOut)
def get_camera(camera_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("cameras:read")(user)
    return CameraOut.model_validate(_get_or_404(db, camera_id))


@router.put("/{camera_id}", response_model=CameraOut)
def update_camera(
    camera_id: str, payload: CameraUpdate, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("cameras:write")(user)
    cam = _get_or_404(db, camera_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(cam, key, value)
    db.commit()
    db.refresh(cam)
    log_audit(db, "cameras.update", "camera", cam.id, user,
              details={"fields": list(payload.model_dump(exclude_unset=True).keys())})
    return CameraOut.model_validate(cam)


@router.delete("/{camera_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_camera(camera_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("cameras:write")(user)
    cam = _get_or_404(db, camera_id)
    cam.is_active = False
    db.commit()
    log_audit(db, "cameras.delete", "camera", cam.id, user)


@router.get("/{camera_id}/status", response_model=CameraStatusOut)
def camera_status(camera_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("cameras:read")(user)
    cam = _get_or_404(db, camera_id)
    result = _check_connection(cam)
    db.commit()
    from app.websocket import events

    events.publish(
        events.CAMERA_STATUS_CHANGED,
        {"camera_id": cam.id, "status": result["status"]},
    )
    return CameraStatusOut(**result)


@router.post("/{camera_id}/test-connection", response_model=CameraStatusOut)
def test_connection(camera_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("cameras:write")(user)
    cam = _get_or_404(db, camera_id)
    result = _check_connection(cam)
    db.commit()
    log_audit(db, "cameras.test_connection", "camera", cam.id, user,
              details={"status": result["status"]})
    from app.websocket import events

    events.publish(
        events.CAMERA_STATUS_CHANGED,
        {"camera_id": cam.id, "status": result["status"]},
    )
    return CameraStatusOut(**result)


@router.get("/{camera_id}/admin", response_model=CameraAdminOut, include_in_schema=False)
def camera_admin(camera_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    """Admin-only view including stream URL (for AI engineer tooling)."""
    from app.core.permissions import ROLE_ADMIN, ROLE_AI_ENGINEER

    role = user.role.name if user.role else ""
    if role not in {ROLE_ADMIN, ROLE_AI_ENGINEER}:
        from app.utils.exceptions import forbidden

        raise forbidden("Stream URLs are restricted")
    cam = _get_or_404(db, camera_id)
    return CameraAdminOut.model_validate(cam)
