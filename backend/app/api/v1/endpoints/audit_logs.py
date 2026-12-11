from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.incident import AuditLog
from app.schemas import AuditLogOut
from app.utils.pagination import Page, PageParams, paginate

router = APIRouter(prefix="/audit-logs", tags=["audit"])


@router.get("", response_model=Page[AuditLogOut])
def list_audit_logs(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    action: str | None = None,
    resource_type: str | None = None,
    user_id: str | None = None,
    date_from=None,
    date_to=None,
    page: int = 1,
    page_size: int = 50,
):
    require_permission("audit:read")(user)
    params = PageParams(page, page_size)
    query = db.query(AuditLog)
    if action:
        query = query.filter(AuditLog.action.ilike(f"%{action}%"))
    if resource_type:
        query = query.filter(AuditLog.resource_type == resource_type)
    if user_id:
        query = query.filter(AuditLog.user_id == user_id)
    if date_from:
        query = query.filter(AuditLog.created_at >= date_from)
    if date_to:
        query = query.filter(AuditLog.created_at <= date_to)
    total = query.count()
    rows = query.order_by(AuditLog.created_at.desc()).offset(params.offset).limit(params.page_size).all()
    items = []
    for log in rows:
        out = AuditLogOut.model_validate(log)
        out.user_name = log.user.full_name if log.user else None
        items.append(out)
    return paginate(items, total, params)
