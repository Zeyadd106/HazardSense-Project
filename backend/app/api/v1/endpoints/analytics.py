from fastapi import APIRouter, Depends, Query

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.services import analytics_service
from sqlalchemy.orm import Session

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
def get_overview(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    days: int = Query(default=30, ge=1, le=365),
):
    require_permission("analytics:read")(user)
    return analytics_service.overview(db, days)


@router.get("/incidents")
def get_incidents(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    days: int = Query(default=30, ge=1, le=365),
):
    require_permission("analytics:read")(user)
    return analytics_service.incidents_breakdown(db, days)


@router.get("/trends")
def get_trends(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    days: int = Query(default=7, ge=1, le=365),
):
    require_permission("analytics:read")(user)
    return {"days": days, "series": analytics_service.trends(db, days)}


@router.get("/severity")
def get_severity(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    days: int = Query(default=30, ge=1, le=365),
):
    require_permission("analytics:read")(user)
    return {"distribution": analytics_service.severity_distribution(db, days)}


@router.get("/detection-types")
def get_detection_types(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    days: int = Query(default=30, ge=1, le=365),
):
    require_permission("analytics:read")(user)
    return {"types": analytics_service.detection_types(db, days)}


@router.get("/response-times")
def get_response_times(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    days: int = Query(default=30, ge=1, le=365),
):
    require_permission("analytics:read")(user)
    return analytics_service.response_times(db, days)


@router.get("/cameras")
def get_cameras(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
):
    require_permission("analytics:read")(user)
    return {"cameras": analytics_service.camera_stats(db)}
