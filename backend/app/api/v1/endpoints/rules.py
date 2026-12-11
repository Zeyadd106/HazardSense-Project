from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.incident import SafetyRule
from app.models.site import Site
from app.schemas import RuleCreate, RuleOut, RuleUpdate
from app.services.audit_service import log_audit
from app.utils.exceptions import bad_request, not_found
from app.utils.pagination import Page, PageParams, new_id, paginate

router = APIRouter(prefix="/rules", tags=["rules"])


def _get_or_404(db: Session, rule_id: str) -> SafetyRule:
    rule = db.get(SafetyRule, rule_id)
    if rule is None:
        raise not_found("Rule")
    return rule


@router.get("", response_model=Page[RuleOut])
def list_rules(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    is_active: bool | None = None,
    site_id: str | None = None,
    page: int = 1,
    page_size: int = 100,
):
    require_permission("rules:read")(user)
    params = PageParams(page, page_size)
    query = db.query(SafetyRule)
    if is_active is not None:
        query = query.filter(SafetyRule.is_active == is_active)
    if site_id:
        query = query.filter(SafetyRule.site_id == site_id)
    total = query.count()
    rows = query.order_by(SafetyRule.name).offset(params.offset).limit(params.page_size).all()
    return paginate([RuleOut.model_validate(r) for r in rows], total, params)


@router.post("", response_model=RuleOut, status_code=201)
def create_rule(payload: RuleCreate, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("rules:write")(user)
    if payload.site_id and db.get(Site, payload.site_id) is None:
        raise bad_request("Unknown site_id")
    rule = SafetyRule(id=new_id("RULE"), **payload.model_dump())
    db.add(rule)
    db.commit()
    db.refresh(rule)
    log_audit(db, "rules.create", "safety_rule", rule.id, user,
              details={"name": rule.name})
    return RuleOut.model_validate(rule)


@router.put("/{rule_id}", response_model=RuleOut)
def update_rule(
    rule_id: str, payload: RuleUpdate, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("rules:write")(user)
    rule = _get_or_404(db, rule_id)
    changes = payload.model_dump(exclude_unset=True)
    if "site_id" in changes and changes["site_id"] and db.get(Site, changes["site_id"]) is None:
        raise bad_request("Unknown site_id")
    for key, value in changes.items():
        setattr(rule, key, value)
    db.commit()
    db.refresh(rule)
    log_audit(db, "rules.update", "safety_rule", rule.id, user, details=changes)
    return RuleOut.model_validate(rule)


@router.delete("/{rule_id}", status_code=204)
def delete_rule(rule_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("rules:write")(user)
    rule = _get_or_404(db, rule_id)
    db.delete(rule)
    db.commit()
    log_audit(db, "rules.delete", "safety_rule", rule.id, user)
