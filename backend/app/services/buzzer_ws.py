"""快抢答 WebSocket 连接管理（单 worker 进程内）。"""

import asyncio
import json
from typing import Any

from fastapi import WebSocket


class BuzzerConnection:
    __slots__ = ("user_id", "websocket", "_lock")

    def __init__(self, user_id: int, websocket: WebSocket) -> None:
        self.user_id = user_id
        self.websocket = websocket
        self._lock = asyncio.Lock()


class BuzzerHub:
    def __init__(self) -> None:
        self._channels: dict[int, dict[int, set[BuzzerConnection]]] = {}

    def register(self, channel_id: int, user_id: int, websocket: WebSocket) -> BuzzerConnection:
        conn = BuzzerConnection(user_id, websocket)
        users = self._channels.setdefault(channel_id, {})
        users.setdefault(user_id, set()).add(conn)
        return conn

    def unregister(self, channel_id: int, conn: BuzzerConnection) -> None:
        users = self._channels.get(channel_id)
        if not users:
            return
        conns = users.get(conn.user_id)
        if conns:
            conns.discard(conn)
            if not conns:
                users.pop(conn.user_id, None)
        if not users:
            self._channels.pop(channel_id, None)

    def online_user_ids(self, channel_id: int) -> set[int]:
        users = self._channels.get(channel_id)
        return set(users.keys()) if users else set()

    def online_count(self, channel_id: int) -> int:
        return len(self.online_user_ids(channel_id))

    async def _send(self, conn: BuzzerConnection, payload: dict[str, Any]) -> bool:
        try:
            async with conn._lock:
                await asyncio.wait_for(
                    conn.websocket.send_text(json.dumps(payload, ensure_ascii=False)),
                    timeout=3,
                )
            return True
        except Exception:
            return False

    async def broadcast(
        self,
        channel_id: int,
        default_payload: dict[str, Any],
        overrides: dict[int, dict[str, Any]] | None = None,
    ) -> None:
        users = self._channels.get(channel_id)
        if not users:
            return
        items: list[tuple[BuzzerConnection, dict[str, Any]]] = []
        for user_id, conns in list(users.items()):
            payload = overrides.get(user_id, default_payload) if overrides is not None else default_payload
            for conn in list(conns):
                items.append((conn, payload))
        if not items:
            return
        results = await asyncio.gather(*(self._send(conn, payload) for conn, payload in items))
        for (conn, _), ok in zip(items, results, strict=True):
            if not ok:
                self.unregister(channel_id, conn)

    async def close_user(
        self,
        channel_id: int,
        user_id: int,
        payload: dict[str, Any] | None = None,
    ) -> None:
        users = self._channels.get(channel_id)
        if not users:
            return
        conns = list(users.pop(user_id, set()))
        if not users:
            self._channels.pop(channel_id, None)
        await self._close_connections(conns, payload)

    async def close_channel(self, channel_id: int, payload: dict[str, Any] | None = None) -> None:
        users = self._channels.pop(channel_id, {})
        conns = [conn for conns in users.values() for conn in conns]
        await self._close_connections(conns, payload)

    async def _close_connections(
        self,
        conns: list[BuzzerConnection],
        payload: dict[str, Any] | None,
    ) -> None:
        async def close_one(conn: BuzzerConnection) -> None:
            try:
                async with conn._lock:
                    if payload is not None:
                        await asyncio.wait_for(
                            conn.websocket.send_text(json.dumps(payload, ensure_ascii=False)),
                            timeout=2,
                        )
                    await conn.websocket.close(code=4001)
            except Exception:
                pass

        await asyncio.gather(*(close_one(c) for c in conns), return_exceptions=True)


hub = BuzzerHub()
