"""WebSocket connection manager for real-time alert/incident events."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Tracks authenticated sockets per user and fans out events."""

    def __init__(self) -> None:
        # user_id -> set of websockets
        self._connections: dict[str, set[WebSocket]] = {}
        self._lock = asyncio.Lock()
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, websocket: WebSocket, user_id: str) -> None:
        self.loop = asyncio.get_running_loop()
        await websocket.accept()
        async with self._lock:
            self._connections.setdefault(user_id, set()).add(websocket)
        logger.info("WS client connected: user=%s total=%d", user_id, self.total())

    async def disconnect(self, websocket: WebSocket, user_id: str) -> None:
        async with self._lock:
            conns = self._connections.get(user_id)
            if conns:
                conns.discard(websocket)
                if not conns:
                    self._connections.pop(user_id, None)

    def total(self) -> int:
        return sum(len(s) for s in self._connections.values())

    async def send_to_user(self, user_id: str, event: dict[str, Any]) -> None:
        async with self._lock:
            conns = list(self._connections.get(user_id, set()))
        await self._fanout(conns, event)

    async def broadcast(self, event: dict[str, Any], user_ids: list[str] | None = None) -> None:
        async with self._lock:
            if user_ids is None:
                conns = [ws for s in self._connections.values() for ws in s]
            else:
                conns = [ws for uid in user_ids for ws in self._connections.get(uid, set())]
        await self._fanout(conns, event)

    async def _fanout(self, conns: list[WebSocket], event: dict[str, Any]) -> None:
        if not conns:
            return
        payload = json.dumps({"type": event.get("type", "event"), "data": event.get("data", {}), "ts": event.get("ts")})
        dead = []
        for ws in conns:
            try:
                await ws.send_text(payload)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    for s in self._connections.values():
                        s.discard(ws)


manager = ConnectionManager()
