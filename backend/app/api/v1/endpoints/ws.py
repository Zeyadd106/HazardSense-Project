import asyncio
import json
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.database import SessionLocal
from app.core.dependencies import get_current_user
from app.models.user import User
from app.websocket.manager import manager

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/ws")


@router.websocket("/alerts")
async def alerts_ws(websocket: WebSocket, token: str | None = None):
    """Authenticated WebSocket for real-time alert/incident events.

    Connect with `?token=<access_token>` (browsers can't set headers on WS).
    """
    db = SessionLocal()
    try:
        user: User | None = None
        try:
            user = get_current_user(websocket, db)  # type: ignore[arg-type]
        except Exception:
            await websocket.close(code=4401)
            return
        if user is None:
            await websocket.close(code=4401)
            return

        await manager.connect(websocket, user.id)
        await websocket.send_text(
            json.dumps({"type": "connected", "data": {"user_id": user.id}, "ts": None})
        )

        while True:
            try:
                # Client may send pings/acks; ignore payload but keep alive.
                msg = await asyncio.wait_for(websocket.receive_text(), timeout=30)
                if msg == "ping":
                    await websocket.send_text(json.dumps({"type": "pong", "data": {}, "ts": None}))
            except asyncio.TimeoutError:
                await websocket.send_text(json.dumps({"type": "ping", "data": {}, "ts": None}))
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        logger.warning("WS error for user %s: %s", getattr(user, "id", "?"), exc)
    finally:
        if user:
            await manager.disconnect(websocket, user.id)
        db.close()
