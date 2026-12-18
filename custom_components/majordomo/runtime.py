from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from datetime import datetime, timedelta

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .butler import Butler
from .house import House, Utterance
from .model import Config

_LOGGER = logging.getLogger(__name__)

TICK = timedelta(seconds=30)


class Majordomo:
    """Feeds Home Assistant state changes into the house logic and speaks the result."""

    def __init__(self, hass: HomeAssistant, config: Config) -> None:
        self.hass = hass
        self.config = config
        self.house = House(config)
        self.butler = Butler(
            async_get_clientsession(hass),
            config.llm_url,
            config.llm_key,
            config.llm_timeout_s,
            config.llm_temperature,
        )
        self.queue: asyncio.Queue[Utterance] = asyncio.Queue(maxsize=5)
        self.speech_enabled = True
        self.last_line: str | None = None
        self._listeners: list[Callable[[], None]] = []

    @callback
    def async_start(self, entry: ConfigEntry) -> None:
        watched = self.config.watched_entities()
        states = [s for e in watched if (s := self.hass.states.get(e)) is not None]
        self.house.prime(
            [s.as_dict() for s in states],
            time.time(),
            {s.entity_id: s.last_changed.timestamp() for s in states},
        )
        missing = sorted(watched - {s.entity_id for s in states})
        if missing:
            _LOGGER.warning("Entities not found in Home Assistant: %s", ", ".join(missing))

        entry.async_on_unload(
            async_track_state_change_event(self.hass, list(watched), self._on_change)
        )
        entry.async_on_unload(async_track_time_interval(self.hass, self._on_tick, TICK))
        entry.async_create_background_task(self.hass, self._speaker(), "majordomo speaker")

    @callback
    def async_add_listener(self, listener: Callable[[], None]) -> Callable[[], None]:
        self._listeners.append(listener)
        return lambda: self._listeners.remove(listener)

    @callback
    def _on_change(self, event: Event[EventStateChangedData]) -> None:
        new_state = event.data["new_state"]
        if new_state is None:
            return
        self._emit(self.house.on_change(new_state.as_dict(), time.time(), dt_util.now()))

    @callback
    def _on_tick(self, _now: datetime) -> None:
        self._emit(self.house.tick(time.time(), dt_util.now()))

    @callback
    def _emit(self, utterances: list[Utterance]) -> None:
        for u in utterances:
            if not self.speech_enabled:
                _LOGGER.info("Speech off, would speak in %s about: %s", u.room, u.fact)
            elif self.queue.full():
                _LOGGER.warning("Speech queue full, dropping %r", u)
            else:
                self.queue.put_nowait(u)

    async def _speaker(self) -> None:
        while True:
            utterance = await self.queue.get()
            try:
                await self.say(utterance.fact, utterance.media_player, utterance.audience)
            except Exception:
                _LOGGER.exception("Could not speak %r", utterance)
            finally:
                self.queue.task_done()

    async def say(self, fact: str, media_player: str, audience: str | None = None) -> str:
        line = await self.butler.phrase(fact, audience or self.house.audience())
        _LOGGER.info("[%s] %s", media_player, line)
        await self._speak(media_player, line)
        self.last_line = line
        for listener in list(self._listeners):
            listener()
        return line

    async def _speak(self, media_player: str, message: str) -> None:
        # Home Assistant exposes switches this integration must never touch:
        # tts.speak is the only service it calls.
        data = {
            "entity_id": self.config.tts_engine,
            "media_player_entity_id": media_player,
            "message": message,
            "language": self.config.tts_language,
        }
        if self.config.tts_options:
            data["options"] = self.config.tts_options
        await self.hass.services.async_call("tts", "speak", data, blocking=True)
