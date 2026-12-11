from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.core.security import hash_password
from app.models.user import Role, User
from app.schemas import RoleOut, UserCreate, UserOut, UserUpdate
from app.services.audit_service import log_audit
from app.utils.exceptions import bad_request, conflict, not_found
from app.utils.pagination import Page, PageParams, new_id, paginate

router = APIRouter(prefix="/users", tags=["users"])


def _get_or_404(db: Session, user_id: str) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise not_found("User")
    return user


@router.get("/roles", response_model=list[RoleOut])
def list_roles(db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("users:read")(user)
    return db.query(Role).order_by(Role.name).all()


@router.get("", response_model=Page[UserOut])
def list_users(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    q: str | None = Query(default=None),
    role_id: str | None = None,
    is_active: bool | None = None,
    page: int = 1,
    page_size: int = 50,
):
    require_permission("users:read")(user)
    params = PageParams(page, page_size)
    query = db.query(User)
    if q:
        like = f"%{q}%"
        query = query.filter(
            (User.full_name.ilike(like)) | (User.email.ilike(like))
        )
    if role_id:
        query = query.filter(User.role_id == role_id)
    if is_active is not None:
        query = query.filter(User.is_active == is_active)
    total = query.count()
    rows = query.order_by(User.full_name).offset(params.offset).limit(params.page_size).all()
    return paginate([UserOut.model_validate(u) for u in rows], total, params)


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: UserCreate, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("users:write")(user)
    if db.query(User).filter(User.email == payload.email.lower()).first():
        raise conflict("Email already registered")
    if db.get(Role, payload.role_id) is None:
        raise bad_request("Unknown role_id")
    new_user = User(
        id=new_id("USR"),
        full_name=payload.full_name,
        name_ar=payload.name_ar,
        email=payload.email.lower(),
        hashed_password=hash_password(payload.password),
        role_id=payload.role_id,
        site_id=payload.site_id,
        department=payload.department,
        is_active=payload.is_active,
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)
    log_audit(db, "users.create", "user", new_user.id, user,
              details={"email": new_user.email})
    return UserOut.model_validate(new_user)


@router.get("/{user_id}", response_model=UserOut)
def get_user(user_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("users:read")(user)
    return UserOut.model_validate(_get_or_404(db, user_id))


@router.put("/{user_id}", response_model=UserOut)
def update_user(
    user_id: str, payload: UserUpdate, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("users:write")(user)
    target = _get_or_404(db, user_id)
    data = payload.model_dump(exclude_unset=True)
    password = data.pop("password", None)
    if "email" in data and data["email"]:
        data["email"] = data["email"].lower()
        existing = db.query(User).filter(User.email == data["email"], User.id != user_id).first()
        if existing:
            raise conflict("Email already registered")
    if "role_id" in data and data["role_id"] and db.get(Role, data["role_id"]) is None:
        raise bad_request("Unknown role_id")
    for key, value in data.items():
        setattr(target, key, value)
    if password:
        target.hashed_password = hash_password(password)
        target.token_version += 1  # revoke sessions on password change
    db.commit()
    db.refresh(target)
    log_audit(db, "users.update", "user", target.id, user,
              details={"fields": list(data.keys()) + (["password"] if password else [])})
    return UserOut.model_validate(target)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_user(user_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("users:delete")(user)
    target = _get_or_404(db, user_id)
    if target.id == user.id:
        raise bad_request("Cannot deactivate your own account")
    target.is_active = False
    target.token_version += 1
    db.commit()
    log_audit(db, "users.deactivate", "user", target.id, user)
