import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.incident import Conference, ConferenceMessage, ConferenceParticipant, Incident
from app.models.user import User
from app.schemas import (
    ConferenceCreate,
    ConferenceMessageCreate,
    ConferenceMessageOut,
    ConferenceOut,
    ConferenceParticipantOut,
)
from app.services.audit_service import log_audit
from app.utils.exceptions import bad_request, conflict, not_found
from app.utils.pagination import new_id

router = APIRouter(prefix="/conferences", tags=["conferences"])


def _get_or_404(db: Session, conf_id: str) -> Conference:
    conf = db.get(Conference, conf_id)
    if conf is None:
        raise not_found("Conference")
    return conf


def _to_out(db: Session, conf: Conference) -> ConferenceOut:
    out = ConferenceOut.model_validate(conf)
    out.participants = []
    for p in conf.participants:
        po = ConferenceParticipantOut.model_validate(p)
        po.user_name = p.user.full_name if p.user else None
        out.participants.append(po)
    return out


@router.post("", response_model=ConferenceOut, status_code=status.HTTP_201_CREATED)
def create_conference(
    payload: ConferenceCreate, request: Request, db: Session = Depends(get_db), user: CurrentUser = None
):
    require_permission("conferences:write")(user)
    if payload.incident_id:
        inc = db.get(Incident, payload.incident_id)
        if inc is None:
            raise bad_request("Unknown incident_id")

    conf = Conference(
        id=new_id("CONF"),
        incident_id=payload.incident_id,
        host_id=user.id,
        status="active",
        started_at=datetime.now(timezone.utc),
        conference_provider=payload.provider,
        external_room_id=secrets.token_urlsafe(12) if payload.provider == "builtin" else None,
    )
    db.add(conf)
    db.flush()

    # Host joins automatically; add requested participants.
    participants = {user.id, *payload.participant_ids}
    for uid in participants:
        if db.get(User, uid) is None:
            raise bad_request(f"Unknown participant {uid}")
        db.add(
            ConferenceParticipant(
                id=new_id("CP"),
                conference_id=conf.id,
                user_id=uid,
                joined_at=datetime.now(timezone.utc),
            )
        )
    db.commit()
    db.refresh(conf)
    log_audit(db, "conferences.create", "conference", conf.id, user,
              details={"incident_id": conf.incident_id, "provider": conf.conference_provider},
              ip_address=request.client.host if request.client else None)
    return _to_out(db, conf)


@router.get("/{conf_id}", response_model=ConferenceOut)
def get_conference(conf_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("conferences:read")(user)
    return _to_out(db, _get_or_404(db, conf_id))


@router.post("/{conf_id}/join", response_model=ConferenceOut)
def join_conference(conf_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("conferences:write")(user)
    conf = _get_or_404(db, conf_id)
    if conf.status != "active":
        raise conflict("Conference has ended")
    existing = (
        db.query(ConferenceParticipant)
        .filter(
            ConferenceParticipant.conference_id == conf.id,
            ConferenceParticipant.user_id == user.id,
            ConferenceParticipant.left_at.is_(None),
        )
        .first()
    )
    if existing is None:
        db.add(
            ConferenceParticipant(
                id=new_id("CP"),
                conference_id=conf.id,
                user_id=user.id,
                joined_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        db.refresh(conf)
    return _to_out(db, conf)


@router.post("/{conf_id}/end", response_model=ConferenceOut)
def end_conference(
    conf_id: str, request: Request, db: Session = Depends(get_db), user: CurrentUser = None
):
    conf = _get_or_404(db, conf_id)
    role = user.role.name if user.role else ""
    if conf.host_id != user.id and role != "System Administrator":
        from app.utils.exceptions import forbidden

        raise forbidden("Only the host or an admin can end the conference")
    if conf.status == "ended":
        return _to_out(db, conf)
    now = datetime.now(timezone.utc)
    conf.status = "ended"
    conf.ended_at = now
    for p in conf.participants:
        if p.left_at is None:
            p.left_at = now
    db.commit()
    db.refresh(conf)
    log_audit(db, "conferences.end", "conference", conf.id, user,
              ip_address=request.client.host if request.client else None)
    return _to_out(db, conf)


@router.get("/{conf_id}/messages", response_model=list[ConferenceMessageOut])
def list_messages(conf_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("conferences:read")(user)
    _get_or_404(db, conf_id)
    rows = (
        db.query(ConferenceMessage)
        .filter(ConferenceMessage.conference_id == conf_id)
        .order_by(ConferenceMessage.created_at)
        .all()
    )
    out = []
    for m in rows:
        mo = ConferenceMessageOut.model_validate(m)
        mo.author_name = m.user.full_name if m.user else None
        out.append(mo)
    return out


@router.post("/{conf_id}/messages", response_model=ConferenceMessageOut, status_code=status.HTTP_201_CREATED)
def send_message(
    conf_id: str, payload: ConferenceMessageCreate, db: Session = Depends(get_db), user: CurrentUser = None
):
    conf = _get_or_404(db, conf_id)
    if conf.status != "active":
        raise conflict("Conference has ended")
    msg = ConferenceMessage(
        id=new_id("MSG"),
        conference_id=conf.id,
        user_id=user.id,
        text=payload.text,
        created_at=datetime.now(timezone.utc),
    )
    db.add(msg)
    db.commit()
    db.refresh(msg)
    out = ConferenceMessageOut.model_validate(msg)
    out.author_name = user.full_name
    return out
