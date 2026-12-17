"""Decides when the butler speaks, where and about what. Pure logic, no I/O."""

from __future__ import annotations

import random
from dataclasses import dataclass
from datetime import datetime, time
from typing import Any

from . import facts
from .config import Config, Room
from .detectors import (
    ApplianceDetector,
    EdgeDetector,
    Event,
    PresenceDetector,
    ThresholdDetector,
)


@dataclass(frozen=True)
class Utterance:
    room: str
    media_player: str
    fact: str
    audience: str


def in_quiet_hours(now: time, start: time | None, end: time | None) -> bool:
    if start is None or end is None:
        return False
    if start <= end:
        return start <= now < end
    return now >= start or now < end


class House:
    def __init__(self, config: Config, rng: random.Random | None = None):
        self.config = config
        self.rng = rng or random.Random()
        self.states: dict[str, dict[str, Any]] = {}
        self.pending: list[Event] = []
        self.rooms = {r.name: r for r in config.rooms}
        self.presence = {r.presence: PresenceDetector(r) for r in config.rooms}
        self.appliances = {a.power: ApplianceDetector(a) for a in config.appliances}
        self.thresholds: dict[str, ThresholdDetector] = {}
        if config.battery_soc:
            self.thresholds[config.battery_soc] = ThresholdDetector(
                "battery_full",
                "Der Hausakku ist voll geladen.",
                config.battery_full_at,
                config.battery_full_at - 5,
            )
        self.edges: dict[str, EdgeDetector] = {}
        if config.car_connected:
            self.edges[config.car_connected] = EdgeDetector(
                "car_connected", "Das Auto wurde an die Wallbox angesteckt."
            )
        self._last_spoken: dict[str, float] = {}

    def prime(
        self, states: list[dict[str, Any]], now: float, last_changed: dict[str, float]
    ) -> None:
        for s in states:
            self.states[s["entity_id"]] = s
        for entity, detector in self.presence.items():
            if entity in self.states:
                detector.prime(
                    self.states[entity]["state"], last_changed.get(entity, now)
                )
        for entity, detector in self.thresholds.items():
            if entity in self.states:
                detector.prime(self.states[entity]["state"])
        for entity, detector in self.edges.items():
            if entity in self.states:
                detector.prime(self.states[entity]["state"])

    def audience(self) -> str:
        home = [
            name
            for entity, name in self.config.persons.items()
            if self.states.get(entity, {}).get("state") == "home"
        ]
        return home[0] if len(home) == 1 else "den Anwesenden"

    def occupied_rooms(self) -> list[Room]:
        return [self.rooms[d.room.name] for d in self.presence.values() if d.occupied]

    def _quiet(self, wall: datetime) -> bool:
        return in_quiet_hours(
            wall.time(), self.config.quiet_start, self.config.quiet_end
        )

    def _can_speak(self, room: Room, now: float) -> bool:
        last = self._last_spoken.get(room.name)
        return last is None or now - last >= self.config.min_gap_s

    def _say(self, room: Room, fact: str, now: float) -> Utterance:
        self._last_spoken[room.name] = now
        return Utterance(room.name, room.media_player, fact, self.audience())

    def _expire(self, now: float) -> None:
        self.pending = [e for e in self.pending if now - e.at < self.config.event_ttl_s]

    def _handle(self, event: Event, now: float, wall: datetime) -> list[Utterance]:
        if event.kind == "arrival":
            room = self.rooms[event.room]  # type: ignore[index]
            if self._quiet(wall):
                return []
            if self.pending:
                fact = self.pending.pop(0).fact
            elif self.rng.random() < room.remark_chance:
                fact = facts.random_fact(self.states, self.config.facts, wall, self.rng)
            else:
                return []
            return [self._say(room, fact, now)]

        self.pending = [e for e in self.pending if e.fact != event.fact]
        if not self._quiet(wall):
            for room in self.occupied_rooms():
                if self._can_speak(room, now):
                    return [self._say(room, event.fact, now)]
        self.pending.append(event)
        return []

    def on_change(
        self, new_state: dict[str, Any], now: float, wall: datetime
    ) -> list[Utterance]:
        entity = new_state["entity_id"]
        self.states[entity] = new_state
        state = new_state.get("state", "")
        self._expire(now)
        event: Event | None = None
        if entity in self.presence:
            event = self.presence[entity].update(state, now)
        elif entity in self.appliances:
            event = self.appliances[entity].update(state, now)
        elif entity in self.thresholds:
            event = self.thresholds[entity].update(state, now)
        elif entity in self.edges:
            event = self.edges[entity].update(state, now)
        return self._handle(event, now, wall) if event else []

    def tick(self, now: float, wall: datetime) -> list[Utterance]:
        self._expire(now)
        out: list[Utterance] = []
        for detector in self.appliances.values():
            event = detector.tick(now)
            if event:
                out += self._handle(event, now, wall)
        return out
