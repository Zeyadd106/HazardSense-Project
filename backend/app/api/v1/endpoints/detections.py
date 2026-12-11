from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.incident import Detection
from app.schemas import DetectionOut
from app.utils.pagination import Page, PageParams, paginate

router = APIRouter(prefix="/detections", tags=["detections"])


@router.get("", response_model=Page[DetectionOut])
def list_detections(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    camera_id: str | None = None,
    incident_id: str | None = None,
    upload_id: str | None = None,
    detection_type: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    page: int = 1,
    page_size: int = 50,
):
    require_permission("detections:read")(user)
    params = PageParams(page, page_size)
    query = db.query(Detection)
    if camera_id:
        query = query.filter(Detection.camera_id == camera_id)
    if incident_id:
        query = query.filter(Detection.incident_id == incident_id)
    if upload_id:
        query = query.filter(Detection.upload_id == upload_id)
    if detection_type:
        query = query.filter(Detection.detection_type.ilike(f"%{detection_type}%"))
    if date_from:
        query = query.filter(Detection.timestamp >= date_from)
    if date_to:
        query = query.filter(Detection.timestamp <= date_to)
    total = query.count()
    rows = (
        query.order_by(Detection.timestamp.desc())
        .offset(params.offset)
        .limit(params.page_size)
        .all()
    )
    return paginate([DetectionOut.model_validate(d) for d in rows], total, params)
