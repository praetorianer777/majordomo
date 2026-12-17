"""Turn raw state changes into house events, independent of Home Assistant I/O."""

from __future__ import annotations

from dataclasses import dataclass

from .config import Appliance, Room


@dataclass(frozen=True)
class Event:
    kind: str
    fact: str
    at: float
    room: str | None = None


def _num(state: str | None) -> float | None:
    try:
        return float(state)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return None


class ApplianceDetector:
    """Reports an appliance as done after it ran long enough and then stayed idle."""

    def __init__(self, spec: Appliance):
        self.spec = spec
        self._above_since: float | None = None
        self._running = False
        self._below_since: float | None = None

    def update(self, state: str, now: float) -> Event | None:
        watts = _num(state)
        if watts is None:
            return None
        s = self.spec
        if watts > s.running_above_w:
            self._below_since = None
            if self._above_since is None:
                self._above_since = now
            if now - self._above_since >= s.running_for_s:
                self._running = True
            return None
        self._above_since = None
        if not self._running or watts >= s.idle_below_w:
            return None
        if self._below_since is None:
            self._below_since = now
        return self.tick(now)

    def tick(self, now: float) -> Event | None:
        """Called periodically too, because an idle appliance stops reporting changes."""
        if (
            self._running
            and self._below_since is not None
            and now - self._below_since >= self.spec.idle_for_s
        ):
            self._running = False
            self._below_since = None
            return Event("appliance_done", f"{self.spec.name} ist fertig.", now)
        return None


class PresenceDetector:
    """Reports an arrival when a room turns occupied after being empty long enough."""

    def __init__(self, room: Room):
        self.room = room
        self.occupied = False
        self._empty_since: float | None = 0.0
        self._last_greeting: float | None = None

    def prime(self, state: str, since: float) -> None:
        self.occupied = state == "on"
        self._empty_since = None if self.occupied else since

    def update(self, state: str, now: float) -> Event | None:
        if state == "on":
            was_empty_since = self._empty_since
            already = self.occupied
            self.occupied = True
            self._empty_since = None
            if already or was_empty_since is None:
                return None
            if now - was_empty_since < self.room.min_absence_s:
                return None
            if (
                self._last_greeting is not None
                and now - self._last_greeting < self.room.greeting_cooldown_s
            ):
                return None
            self._last_greeting = now
            return Event(
                "arrival", "Jemand betritt den Raum.", now, room=self.room.name
            )
        if state == "off" and self.occupied:
            self.occupied = False
            self._empty_since = now
        return None


class ThresholdDetector:
    """Fires once when a numeric sensor reaches a level, re-arms after it drops below."""

    def __init__(self, kind: str, fact: str, level: float, rearm_below: float):
        self.kind, self.fact, self.level, self.rearm_below = (
            kind,
            fact,
            level,
            rearm_below,
        )
        self._armed = False

    def prime(self, state: str) -> None:
        value = _num(state)
        self._armed = value is not None and value < self.level

    def update(self, state: str, now: float) -> Event | None:
        value = _num(state)
        if value is None:
            return None
        if value < self.rearm_below:
            self._armed = True
        elif value >= self.level and self._armed:
            self._armed = False
            return Event(self.kind, self.fact, now)
        return None


class EdgeDetector:
    """Fires when a binary sensor switches from off to on."""

    def __init__(self, kind: str, fact: str):
        self.kind, self.fact = kind, fact
        self._last: str | None = None

    def prime(self, state: str) -> None:
        self._last = state

    def update(self, state: str, now: float) -> Event | None:
        previous, self._last = self._last, state
        if previous == "off" and state == "on":
            return Event(self.kind, self.fact, now)
        return None
