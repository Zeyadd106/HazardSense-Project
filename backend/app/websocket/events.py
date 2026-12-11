"""Helpers to publish domain events to connected WebSocket clients."""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timezone
from typing import Any

from app.websocket.manager import manager

logger = logging.getLogger(__name__)


def event(event_type: str, data: dict[str, Any]) -> dict[str, Any]:
    return {
        "type": event_type,
        "data": data,
        "ts": datetime.now(timezone.utc).isoformat(),
    }


# Event types emitted by the system.
ALERT_CREATED = "alert.created"
ALERT_UPDATED = "alert.updated"
INCIDENT_CREATED = "incident.created"
INCIDENT_UPDATED = "incident.updated"
CAMERA_STATUS_CHANGED = "camera.status_changed"
NOTIFICATION_CREATED = "notification.created"


def publish(event_type: str, data: dict[str, Any], user_ids: list[str] | None = None) -> None:
    """Thread-safe fire-and-forget publish (safe to call from sync endpoints)."""
    loop = manager.loop
    if loop is None or loop.is_closed():
        logger.debug("No WS loop; dropping event %s", event_type)
        return
    try:
        loop.call_soon_threadsafe(
            lambda: asyncio.ensure_future(manager.broadcast(event(event_type, data), user_ids))
        )
    except RuntimeError:
        logger.debug("Event loop unavailable; dropping WS event %s", event_type)
