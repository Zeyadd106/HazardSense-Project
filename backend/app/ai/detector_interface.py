"""Pluggable AI detector interface.

HazardSense supports multiple detection classes:
  person, helmet, vest, zone_intrusion, fall, abnormal_activity, fire, smoke

A concrete detector (e.g. YOLO-family) implements `DetectorInterface`.
The registry loads at most one active model; when no weights are configured the
inference service reports `model_not_configured` instead of fabricating results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


@dataclass
class RawDetection:
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2 in pixels
    extra: dict[str, Any] = field(default_factory=dict)


class DetectorInterface(Protocol):
    """Contract every inference backend must implement."""

    model_version: str

    def predict(self, image: Any) -> list[RawDetection]:
        """Run inference on a single decoded frame (numpy array / PIL image)."""
        ...

    def predict_batch(self, images: list[Any]) -> list[list[RawDetection]]:
        ...

    def class_names(self) -> dict[int, str]:
        ...

    def health(self) -> dict[str, Any]:
        """Return model health metadata (loaded, device, classes, version)."""
        ...
