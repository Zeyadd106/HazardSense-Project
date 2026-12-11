from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.site import Site
from app.schemas import SiteCreate, SiteOut
from app.services.audit_service import log_audit
from app.utils.exceptions import not_found
from app.utils.pagination import Page, PageParams, new_id, paginate

router = APIRouter(prefix="/sites", tags=["sites"])


@router.get("", response_model=Page[SiteOut])
def list_sites(db: Session = Depends(get_db), user: CurrentUser = None, page: int = 1, page_size: int = 100):
    require_permission("users:read")(user)
    params = PageParams(page, page_size)
    query = db.query(Site).order_by(Site.name)
    total = query.count()
    rows = query.offset(params.offset).limit(params.page_size).all()
    return paginate([SiteOut.model_validate(s) for s in rows], total, params)


@router.post("", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
def create_site(payload: SiteCreate, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("users:write")(user)
    site = Site(id=new_id("SITE"), **payload.model_dump())
    db.add(site)
    db.commit()
    db.refresh(site)
    log_audit(db, "sites.create", "site", site.id, user, details={"name": site.name})
    return SiteOut.model_validate(site)


@router.get("/{site_id}", response_model=SiteOut)
def get_site(site_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("users:read")(user)
    site = db.get(Site, site_id)
    if site is None:
        raise not_found("Site")
    return SiteOut.model_validate(site)
