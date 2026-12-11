"""Model registry — loads and exposes the configured detector.

Configuration (env):
  AI_MODEL_PATH   path to trained weights (e.g. YOLO .pt)
  AI_MODEL_TYPE   'yolo' (default) | 'onnx' | 'torchscript' (extensible)

If no model path is configured or the file does not exist, `get_detector()`
returns None and callers must surface a `model_not_configured` status.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_detector_instance: Any | None = None
_detector_failed: bool = False


class YoloDetector:
    """YOLO-family detector (Ultralytics). Loaded lazily; optional dependency."""

    def __init__(self, weights_path: str):
        from ultralytics import YOLO  # type: ignore

        self._model = YOLO(weights_path)
        self.model_version = Path(weights_path).name
        self._names: dict[int, str] = {}
        try:
            self._names = {i: n for i, n in self._model.names.items()}
        except Exception:
            pass

    def predict(self, image: Any) -> list:
        from app.ai.detector_interface import RawDetection

        results = self._model.predict(image, verbose=False)
        out: list[RawDetection] = []
        for r in results or []:
            boxes = getattr(r, "boxes", None)
            if boxes is None:
                continue
            for box in boxes:
                cls_id = int(box.cls[0]) if hasattr(box.cls, "__len__") else int(box.cls)
                conf = float(box.conf[0]) if hasattr(box.conf, "__len__") else float(box.conf)
                xyxy = box.xyxy[0].tolist()
                out.append(
                    RawDetection(
                        class_name=self._names.get(cls_id, str(cls_id)),
                        confidence=conf,
                        bbox=tuple(float(v) for v in xyxy),
                    )
                )
        return out

    def predict_batch(self, images: list[Any]) -> list[list]:
        return [self.predict(img) for img in images]

    def class_names(self) -> dict[int, str]:
        return self._names

    def health(self) -> dict[str, Any]:
        return {
            "loaded": True,
            "model_version": self.model_version,
            "classes": list(self._names.values()),
        }


_DETECTOR_BUILDERS = {
    "yolo": lambda path: YoloDetector(path),
}


def get_detector() -> Any | None:
    """Return the configured detector instance, or None if unavailable."""
    global _detector_instance, _detector_failed
    if _detector_instance is not None or _detector_failed:
        return _detector_instance

    settings = get_settings()
    path = settings.ai_model_path
    if not path:
        logger.info("AI_MODEL_PATH not configured — detector disabled")
        _detector_failed = True
        return None
    if not Path(path).exists():
        logger.warning("AI model file not found at %s", path)
        _detector_failed = True
        return None

    builder = _DETECTOR_BUILDERS.get(settings.ai_model_type, _DETECTOR_BUILDERS["yolo"])
    try:
        _detector_instance = builder(path)
        logger.info("Loaded AI detector %s", path)
    except Exception as exc:  # e.g. ultralytics not installed
        logger.warning("Failed to load AI detector: %s", exc)
        _detector_failed = True
    return _detector_instance


def reset_detector() -> None:
    global _detector_instance, _detector_failed
    _detector_instance = None
    _detector_failed = False
