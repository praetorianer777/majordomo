"""Minimal Home Assistant websocket client that can read states and speak, nothing else."""

from __future__ import annotations

import asyncio
import itertools
import logging
from typing import Any

import aiohttp

log = logging.getLogger(__name__)

# Home Assistant exposes switches this service must never touch, so service
# calls are limited to this list.
ALLOWED_SERVICES = frozenset({("tts", "speak")})


class ServiceNotAllowed(PermissionError):
    pass


class HomeAssistant:
    def __init__(self, session: aiohttp.ClientSession, url: str, token: str):
        self.session = session
        self.ws_url = url.replace("http", "ws", 1) + "/api/websocket"
        self.token = token
        self.changes: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._ids = itertools.count(1)
        self._ws: aiohttp.ClientWebSocketResponse | None = None
        self._waiting: dict[int, asyncio.Future[Any]] = {}
        self._reader: asyncio.Task[None] | None = None
        self._entities: set[str] = set()

    async def connect(self, entities: set[str]) -> None:
        self._entities = entities
        self._ws = await self.session.ws_connect(self.ws_url, heartbeat=30)
        hello = await self._ws.receive_json()
        if hello.get("type") != "auth_required":
            raise ConnectionError(f"unexpected greeting: {hello}")
        await self._ws.send_json({"type": "auth", "access_token": self.token})
        reply = await self._ws.receive_json()
        if reply.get("type") != "auth_ok":
            raise ConnectionError("authentication failed")
        log.info("Connected to Home Assistant %s", reply.get("ha_version"))
        self._reader = asyncio.create_task(self._read())
        await self._request({"type": "subscribe_events", "event_type": "state_changed"})

    async def wait_closed(self) -> None:
        assert self._reader is not None
        await self._reader

    async def close(self) -> None:
        if self._reader is not None:
            self._reader.cancel()
        if self._ws is not None:
            await self._ws.close()

    async def _read(self) -> None:
        assert self._ws is not None
        try:
            async for msg in self._ws:
                if msg.type != aiohttp.WSMsgType.TEXT:
                    break
                data = msg.json()
                if data.get("type") == "result":
                    future = self._waiting.pop(data.get("id"), None)
                    if future and not future.done():
                        future.set_result(data)
                elif data.get("type") == "event":
                    new_state = data["event"].get("data", {}).get("new_state")
                    if new_state and new_state["entity_id"] in self._entities:
                        self.changes.put_nowait(new_state)
        finally:
            for future in self._waiting.values():
                if not future.done():
                    future.set_exception(ConnectionError("websocket closed"))
            self._waiting.clear()

    async def _request(self, payload: dict[str, Any], timeout: float = 30) -> Any:
        assert self._ws is not None
        msg_id = next(self._ids)
        future: asyncio.Future[Any] = asyncio.get_running_loop().create_future()
        self._waiting[msg_id] = future
        await self._ws.send_json({"id": msg_id, **payload})
        reply = await asyncio.wait_for(future, timeout)
        if not reply.get("success"):
            raise RuntimeError(f"{payload.get('type')} failed: {reply.get('error')}")
        return reply.get("result")

    async def get_states(self) -> list[dict[str, Any]]:
        return await self._request({"type": "get_states"})

    async def call_service(
        self, domain: str, service: str, data: dict[str, Any]
    ) -> None:
        if (domain, service) not in ALLOWED_SERVICES:
            raise ServiceNotAllowed(f"{domain}.{service}")
        await self._request(
            {
                "type": "call_service",
                "domain": domain,
                "service": service,
                "service_data": data,
            },
            timeout=60,
        )

    async def speak(
        self,
        engine: str,
        media_player: str,
        message: str,
        language: str,
        options: dict[str, Any],
    ) -> None:
        data: dict[str, Any] = {
            "entity_id": engine,
            "media_player_entity_id": media_player,
            "message": message,
            "language": language,
        }
        if options:
            data["options"] = options
        await self.call_service("tts", "speak", data)
