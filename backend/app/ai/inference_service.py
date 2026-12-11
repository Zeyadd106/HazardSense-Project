"""Inference service — turns video uploads into persisted detections.

Pipeline:
  1. OpenCV decodes the stored video and samples frames.
  2. If a detector is configured, each sampled frame is passed through it.
  3. Detections are persisted to `detections` and fed to the rule engine,
     which may raise alerts/incidents (with cooldown deduplication).
  4. If no model is configured the upload status becomes
     `model_not_configured` — frames are still extracted for metadata
     (duration, frame count) but no detections are fabricated.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy.orm import Session

from app.ai.model_registry import get_detector
from app.core.config import get_settings
from app.models.incident import Detection, UploadedVideo
from app.services import rule_engine
from app.utils.pagination import new_id

logger = logging.getLogger(__name__)
settings = get_settings()

SAMPLE_FPS = 2.0  # frames sampled per second of video
MAX_FRAMES = 600


def probe_video(path: Path) -> dict:
    """Extract metadata (duration, fps, frame count) with OpenCV."""
    import cv2

    cap = cv2.VideoCapture(str(path))
    if not cap.isOpened():
        return {"openable": False}
    fps = cap.get(cv2.CAP_PROP_FPS) or 0
    frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    duration = frames / fps if fps else 0
    cap.release()
    return {
        "openable": True,
        "fps": fps,
        "frame_count": frames,
        "duration_sec": round(duration, 2),
    }


def process_video(db: Session, upload: UploadedVideo) -> UploadedVideo:
    """Run the inference pipeline for an uploaded video. Returns updated record."""
    video_path = Path(settings.upload_dir) / upload.stored_path
    if not video_path.exists():
        upload.status = "failed"
        upload.error = "Stored file missing"
        db.commit()
        return upload

    meta = probe_video(video_path)
    if not meta.get("openable"):
        upload.status = "failed"
        upload.error = "Unsupported or corrupt video file (codec not readable by OpenCV)"
        db.commit()
        return upload

    upload.duration_sec = meta["duration_sec"]
    detector = get_detector()
    if detector is None:
        # Honest status: storage + metadata done, inference unavailable.
        upload.status = "model_not_configured"
        upload.error = (
            "No AI model configured. Set AI_MODEL_PATH to trained weights to enable detection."
        )
        db.commit()
        return upload

    try:
        detections = _run_inference(db, upload, video_path, meta, detector)
        upload.status = "completed"
        upload.detections_count = len(detections)
        upload.error = None
    except Exception as exc:
        logger.exception("Inference failed for upload %s", upload.id)
        upload.status = "failed"
        upload.error = str(exc)
    db.commit()
    return upload


def _iter_sampled_frames(video_path: Path, meta: dict):
    import cv2

    fps = meta.get("fps") or 25.0
    step = max(1, int(round(fps / SAMPLE_FPS)))
    cap = cv2.VideoCapture(str(video_path))
    idx = 0
    count = 0
    while count < MAX_FRAMES:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % step == 0:
            yield idx, frame
            count += 1
        idx += 1
    cap.release()


def _run_inference(db: Session, upload: UploadedVideo, video_path: Path, meta: dict, detector):
    import cv2

    from app.core.config import get_settings as _gs

    settings = _gs()
    threshold = settings.ai_confidence_threshold
    fps = meta.get("fps") or 25.0
    persisted: list[Detection] = []

    for frame_idx, frame in _iter_sampled_frames(video_path, meta):
        timestamp = datetime.now(timezone.utc)
        try:
            raw = detector.predict(frame)
        except Exception as exc:
            logger.warning("Detector error on frame %s: %s", frame_idx, exc)
            continue
        h, w = frame.shape[:2]
        for det in raw:
            if det.confidence < threshold:
                continue
            x1, y1, x2, y2 = det.bbox
            detection = Detection(
                id=new_id("DET"),
                camera_id=upload.camera_id,
                incident_id=None,
                upload_id=upload.id,
                detection_type=det.class_name,
                class_name=det.class_name,
                confidence=round(det.confidence, 4),
                bounding_box={
                    "x1": x1 / w,
                    "y1": y1 / h,
                    "x2": x2 / w,
                    "y2": y2 / h,
                    "frame_index": frame_idx,
                    "video_timestamp_sec": round(frame_idx / fps, 2),
                },
                model_version=getattr(detector, "model_version", None),
                timestamp=timestamp,
            )
            db.add(detection)
            persisted.append(detection)
            rule_engine.evaluate_detection(db, detection, upload=upload)

    # Save a representative evidence frame (middle of video) when detections exist.
    if persisted:
        _save_evidence_frame(video_path, meta, persisted[0])
    db.flush()
    return persisted


def _save_evidence_frame(video_path: Path, meta: dict, detection: Detection) -> None:
    try:
        import cv2

        cap = cv2.VideoCapture(str(video_path))
        total = int(meta.get("frame_count") or 0)
        target = total // 2 if total else 0
        cap.set(cv2.CAP_PROP_POS_FRAMES, target)
        ok, frame = cap.read()
        cap.release()
        if not ok:
            return
        snap_dir = Path(settings.upload_dir) / "snapshots"
        snap_dir.mkdir(parents=True, exist_ok=True)
        path = snap_dir / f"{detection.id}.jpg"
        cv2.imwrite(str(path), frame)
        detection.frame_path = str(path.relative_to(settings.upload_dir)).replace("\\", "/")
    except Exception as exc:
        logger.warning("Evidence frame capture failed: %s", exc)
