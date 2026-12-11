from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.incident import SafetyZone
from app.models.site import Site
from app.schemas import ZoneCreate, ZoneOut, ZoneUpdate
from app.services.audit_service import log_audit
from app.utils.exceptions import bad_request, not_found
from app.utils.pagination import Page, PageParams, new_id, paginate

router = APIRouter(prefix="/zones", tags=["zones"])


def _get_or_404(db: Session, zone_id: str) -> SafetyZone:
    zone = db.get(SafetyZone, zone_id)
    if zone is None:
        raise not_found("Zone")
    return zone


@router.get("", response_model=Page[ZoneOut])
def list_zones(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    site_id: str | None = None,
    camera_id: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 100,
):
    require_permission("zones:read")(user)
    params = PageParams(page, page_size)
    query = db.query(SafetyZone)
    if site_id:
        query = query.filter(SafetyZone.site_id == site_id)
    if camera_id:
        query = query.filter(SafetyZone.camera_id == camera_id)
    if is_active is not None:
        query = query.filter(SafetyZone.is_active == is_active)
    total = query.count()
    rows = query.order_by(SafetyZone.name).offset(params.offset).limit(params.page_size).all()
    return paginate([ZoneOut.model_validate(z) for z in rows], total, params)


@router.post("", response_model=ZoneOut, status_code=201)
def create_zone(payload: ZoneCreate, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("zones:write")(user)
    if payload.site_id and db.get(Site, payload.site_id) is None:
        raise bad_request("Unknown site_id")
    zone = SafetyZone(id=new_id("ZONE"), **payload.model_dump())
    db.add(zone)
    db.commit()
    db.refresh(zone)
    log_audit(db, "zones.create", "safety_zone", zone.id, user, details={"name": zone.name})
    return ZoneOut.model_validate(zone)


@router.put("/{zone_id}", response_model=ZoneOut)
def update_zone(
    zone_id: str, payload: ZoneUpdate, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("zones:write")(user)
    zone = _get_or_404(db, zone_id)
    changes = payload.model_dump(exclude_unset=True)
    if "site_id" in changes and changes["site_id"] and db.get(Site, changes["site_id"]) is None:
        raise bad_request("Unknown site_id")
    for key, value in changes.items():
        setattr(zone, key, value)
    db.commit()
    db.refresh(zone)
    log_audit(db, "zones.update", "safety_zone", zone.id, user, details=changes)
    return ZoneOut.model_validate(zone)


@router.delete("/{zone_id}", status_code=204)
def delete_zone(zone_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("zones:write")(user)
    zone = _get_or_404(db, zone_id)
    db.delete(zone)
    db.commit()
    log_audit(db, "zones.delete", "safety_zone", zone.id, user)
