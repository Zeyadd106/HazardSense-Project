from fastapi import APIRouter, Depends, File, Request, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.dependencies import CurrentUser, require_permission
from app.models.incident import UploadedVideo
from app.services.audit_service import log_audit
from app.services.storage_service import resolve_path, save_upload
from app.utils.exceptions import bad_request, forbidden, not_found
from app.utils.pagination import new_id

router = APIRouter(prefix="/files", tags=["files"])


@router.post("/snapshots", status_code=status.HTTP_201_CREATED)
async def upload_snapshot(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: CurrentUser = None,
):
    """Store an evidence snapshot captured by an authorized client."""
    require_permission("incidents:evidence")(user)
    data = await file.read()
    ext = file.filename.rsplit(".", 1)[-1].lower() if file.filename and "." in file.filename else "jpg"
    if ext not in {"jpg", "jpeg", "png", "webp"}:
        raise bad_request("Unsupported image type")
    relative = save_upload(data, f"snapshot.{ext}", kind="snapshots")
    log_audit(db, "files.snapshot_upload", "file", relative, user)
    return {"path": relative, "url": f"/api/v1/files/{relative}"}


@router.get("/{file_path:path}")
def serve_file(file_path: str, request: Request, db: Session = Depends(get_db), user: CurrentUser = None):
    """Authorized file serving — path traversal safe, permission checked."""
    # Evidence files require incident:evidence; uploads require uploads:read.
    top = file_path.split("/", 1)[0]
    if top == "videos":
        require_permission("uploads:read")(user)
    else:
        require_permission("incidents:evidence")(user)

    resolved = resolve_path(file_path)
    if resolved is None:
        raise not_found("File")
    log_audit(db, "files.access", "file", file_path, user,
              ip_address=request.client.host if request.client else None)
    return FileResponse(resolved)
