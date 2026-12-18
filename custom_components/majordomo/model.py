from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import time
from typing import Any

from .const import (
    CONF_ADDRESS,
    CONF_BATTERY_FULL_AT,
    CONF_BATTERY_SOC,
    CONF_CAR_CONNECTED,
    CONF_EVENT_TTL,
    CONF_GREETING_COOLDOWN,
    CONF_IDLE_BELOW,
    CONF_IDLE_FOR,
    CONF_LLM_KEY,
    CONF_LLM_TEMPERATURE,
    CONF_LLM_TIMEOUT,
    CONF_LLM_URL,
    CONF_MEDIA_PLAYER,
    CONF_MIN_ABSENCE,
    CONF_MIN_GAP,
    CONF_PERSON,
    CONF_POWER,
    CONF_PRESENCE,
    CONF_QUIET_END,
    CONF_QUIET_START,
    CONF_REMARK_CHANCE,
    CONF_RUNNING_ABOVE,
    CONF_RUNNING_FOR,
    CONF_TTS_ENTITY,
    CONF_TTS_LANGUAGE,
    CONF_TTS_SPEAKER,
    CONF_TTS_VOICE,
    DEFAULTS,
    FACT_KEYS,
    SUBENTRY_APPLIANCE,
    SUBENTRY_PERSON,
    SUBENTRY_ROOM,
)


@dataclass(frozen=True)
class Room:
    name: str
    presence: str
    media_player: str
    min_absence_s: float = 600
    greeting_cooldown_s: float = 900
    remark_chance: float = 0.8


@dataclass(frozen=True)
class Appliance:
    name: str
    power: str
    running_above_w: float
    running_for_s: float
    idle_below_w: float
    idle_for_s: float


@dataclass(frozen=True)
class Config:
    llm_url: str
    llm_key: str | None
    llm_timeout_s: float
    llm_temperature: float
    tts_engine: str
    tts_language: str
    tts_options: dict[str, Any]
    quiet_start: time | None
    quiet_end: time | None
    persons: dict[str, str]
    rooms: list[Room]
    event_ttl_s: float
    min_gap_s: float
    appliances: list[Appliance] = field(default_factory=list)
    battery_soc: str | None = None
    battery_full_at: float = 99.5
    car_connected: str | None = None
    facts: dict[str, str] = field(default_factory=dict)

    def watched_entities(self) -> set[str]:
        ids = {r.presence for r in self.rooms}
        ids |= {a.power for a in self.appliances}
        ids |= set(self.persons)
        ids |= {e for e in (self.battery_soc, self.car_connected) if e}
        ids |= set(self.facts.values())
        return ids


def parse_time(value: str | None) -> time | None:
    """Accept HH:MM and the HH:MM:SS that Home Assistant's time selector returns."""
    if not value:
        return None
    hours, minutes, *_ = str(value).split(":")
    return time(int(hours), int(minutes))


def build_config(
    options: Mapping[str, Any], subentries: Iterable[tuple[str, str, Mapping[str, Any]]]
) -> Config:
    """Build the runtime config from entry options and (type, title, data) subentries."""
    opts = {**DEFAULTS, **{k: v for k, v in options.items() if v not in (None, "")}}
    rooms: list[Room] = []
    appliances: list[Appliance] = []
    persons: dict[str, str] = {}
    for kind, title, data in subentries:
        if kind == SUBENTRY_ROOM:
            rooms.append(
                Room(
                    name=title,
                    presence=data[CONF_PRESENCE],
                    media_player=data[CONF_MEDIA_PLAYER],
                    min_absence_s=float(data.get(CONF_MIN_ABSENCE, 600)),
                    greeting_cooldown_s=float(data.get(CONF_GREETING_COOLDOWN, 900)),
                    remark_chance=float(data.get(CONF_REMARK_CHANCE, 0.8)),
                )
            )
        elif kind == SUBENTRY_APPLIANCE:
            appliances.append(
                Appliance(
                    name=title,
                    power=data[CONF_POWER],
                    running_above_w=float(data[CONF_RUNNING_ABOVE]),
                    running_for_s=float(data[CONF_RUNNING_FOR]),
                    idle_below_w=float(data[CONF_IDLE_BELOW]),
                    idle_for_s=float(data[CONF_IDLE_FOR]),
                )
            )
        elif kind == SUBENTRY_PERSON:
            persons[data[CONF_PERSON]] = data[CONF_ADDRESS]

    tts_options = {
        name: opts[key]
        for name, key in (("voice", CONF_TTS_VOICE), ("speaker", CONF_TTS_SPEAKER))
        if opts.get(key)
    }
    return Config(
        llm_url=opts[CONF_LLM_URL],
        llm_key=opts.get(CONF_LLM_KEY),
        llm_timeout_s=float(opts[CONF_LLM_TIMEOUT]),
        llm_temperature=float(opts[CONF_LLM_TEMPERATURE]),
        tts_engine=opts[CONF_TTS_ENTITY],
        tts_language=opts[CONF_TTS_LANGUAGE],
        tts_options=tts_options,
        quiet_start=parse_time(opts.get(CONF_QUIET_START)),
        quiet_end=parse_time(opts.get(CONF_QUIET_END)),
        persons=persons,
        rooms=rooms,
        event_ttl_s=float(opts[CONF_EVENT_TTL]),
        min_gap_s=float(opts[CONF_MIN_GAP]),
        appliances=appliances,
        battery_soc=opts.get(CONF_BATTERY_SOC),
        battery_full_at=float(opts[CONF_BATTERY_FULL_AT]),
        car_connected=opts.get(CONF_CAR_CONNECTED),
        facts={key: opts[f"fact_{key}"] for key in FACT_KEYS if opts.get(f"fact_{key}")},
    )
