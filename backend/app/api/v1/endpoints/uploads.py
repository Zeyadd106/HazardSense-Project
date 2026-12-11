from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.ai.inference_service import process_video
from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.camera import Camera
from app.models.incident import UploadedVideo
from app.models.site import Site
from app.schemas import UploadedVideoOut
from app.services.audit_service import log_audit
from app.services.storage_service import resolve_path, save_upload, validate_video
from app.utils.exceptions import bad_request, not_found
from app.utils.pagination import Page, PageParams, new_id, paginate

router = APIRouter(prefix="/uploads", tags=["uploads"])


@router.post("/videos", response_model=UploadedVideoOut, status_code=status.HTTP_201_CREATED)
async def upload_video(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    camera_id: str | None = Form(default=None),
    site_id: str | None = Form(default=None),
    run_analysis: bool = Form(default=True),
    db: Session = Depends(get_db),
    user: CurrentUser = None,
):
    require_permission("uploads:write")(user)
    data = await file.read()
    error = validate_video(file.filename or "video", file.content_type, len(data))
    if error:
        raise bad_request(error, "invalid_upload")
    if camera_id and db.get(Camera, camera_id) is None:
        raise bad_request("Unknown camera_id")
    if site_id and db.get(Site, site_id) is None:
        raise bad_request("Unknown site_id")

    stored = save_upload(data, file.filename or "video", kind="videos")
    record = UploadedVideo(
        id=new_id("VID"),
        original_filename=file.filename or "video",
        stored_path=stored,
        mime_type=file.content_type,
        size_bytes=len(data),
        status="uploaded",
        uploaded_by=user.id,
        camera_id=camera_id,
        site_id=site_id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    log_audit(db, "uploads.video", "uploaded_video", record.id, user,
              details={"filename": record.original_filename, "size": len(data)})

    if run_analysis:
        record.status = "processing"
        db.commit()
        background_tasks.add_task(_process_in_session, record.id)

    return UploadedVideoOut.model_validate(record)


def _process_in_session(upload_id: str) -> None:
    """Background task: run inference in a fresh DB session."""
    from app.core.database import SessionLocal

    db = SessionLocal()
    try:
        upload = db.get(UploadedVideo, upload_id)
        if upload:
            process_video(db, upload)
    finally:
        db.close()


@router.get("", response_model=Page[UploadedVideoOut])
def list_uploads(
    db: Session = Depends(get_db),
    user: CurrentUser = None,
    page: int = 1,
    page_size: int = 50,
):
    require_permission("uploads:read")(user)
    params = PageParams(page, page_size)
    query = db.query(UploadedVideo).order_by(UploadedVideo.created_at.desc())
    total = query.count()
    rows = query.offset(params.offset).limit(params.page_size).all()
    return paginate([UploadedVideoOut.model_validate(u) for u in rows], total, params)


@router.get("/{upload_id}", response_model=UploadedVideoOut)
def get_upload(upload_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("uploads:read")(user)
    record = db.get(UploadedVideo, upload_id)
    if record is None:
        raise not_found("Upload")
    return UploadedVideoOut.model_validate(record)


@router.post("/{upload_id}/process", response_model=UploadedVideoOut)
def trigger_processing(upload_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("uploads:write")(user)
    record = db.get(UploadedVideo, upload_id)
    if record is None:
        raise not_found("Upload")
    process_video(db, record)
    return UploadedVideoOut.model_validate(record)


@router.get("/{upload_id}/file")
def download_upload(upload_id: str, db: Session = Depends(get_db), user: CurrentUser = None):
    require_permission("uploads:read")(user)
    record = db.get(UploadedVideo, upload_id)
    if record is None:
        raise not_found("Upload")
    path = resolve_path(record.stored_path)
    if path is None:
        raise not_found("File")
    return FileResponse(path, filename=record.original_filename, media_type=record.mime_type)
