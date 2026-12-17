from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import time
from pathlib import Path
from typing import Any

import yaml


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
    ha_url: str
    ha_token: str
    llm_url: str
    llm_key: str | None
    llm_timeout_s: float
    llm_temperature: float
    tts_engine: str
    tts_language: str
    tts_options: dict[str, Any]
    timezone: str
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
    car_range: str | None = None
    facts: dict[str, str] = field(default_factory=dict)

    def watched_entities(self) -> set[str]:
        ids = {r.presence for r in self.rooms}
        ids |= {a.power for a in self.appliances}
        ids |= set(self.persons)
        ids |= {e for e in (self.battery_soc, self.car_connected, self.car_range) if e}
        ids |= set(self.facts.values())
        return ids


def _parse_time(value: str | None) -> time | None:
    if not value:
        return None
    hours, minutes = str(value).split(":")
    return time(int(hours), int(minutes))


def load(path: str | Path, env: dict[str, str] | None = None) -> Config:
    env = dict(os.environ if env is None else env)
    raw = yaml.safe_load(Path(path).read_text()) or {}
    ha = raw.get("home_assistant", {})
    llm = raw.get("llm", {})
    tts = raw.get("tts", {})
    quiet = raw.get("quiet_hours") or {}
    battery = raw.get("battery") or {}
    car = raw.get("car") or {}

    token = env.get("MAJORDOMO_HA_TOKEN")
    if not token:
        raise ValueError("MAJORDOMO_HA_TOKEN is not set")

    return Config(
        ha_url=ha["url"].rstrip("/"),
        ha_token=token,
        llm_url=llm["url"],
        llm_key=env.get("MAJORDOMO_LLM_KEY") or None,
        llm_timeout_s=float(llm.get("timeout_s", 30)),
        llm_temperature=float(llm.get("temperature", 0.7)),
        tts_engine=tts.get("engine", "tts.piper"),
        tts_language=tts.get("language", "de_DE"),
        tts_options=dict(tts.get("options") or {}),
        timezone=raw.get("timezone", "Europe/Berlin"),
        quiet_start=_parse_time(quiet.get("start")),
        quiet_end=_parse_time(quiet.get("end")),
        persons=dict(raw.get("persons") or {}),
        rooms=[
            Room(name=name, **spec) for name, spec in (raw.get("rooms") or {}).items()
        ],
        event_ttl_s=float(raw.get("event_ttl_s", 10800)),
        min_gap_s=float(raw.get("min_gap_s", 45)),
        appliances=[Appliance(**a) for a in raw.get("appliances") or []],
        battery_soc=battery.get("soc"),
        battery_full_at=float(battery.get("full_at", 99.5)),
        car_connected=car.get("connected"),
        car_range=car.get("range"),
        facts=dict(raw.get("facts") or {}),
    )
