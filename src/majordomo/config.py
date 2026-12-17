from __future__ import annotations

import json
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
    ha_ws_url: str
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
    token = env.get("MAJORDOMO_HA_TOKEN")
    if not token:
        raise ValueError("MAJORDOMO_HA_TOKEN is not set")
    url = raw.get("home_assistant", {})["url"].rstrip("/")
    return _build(
        raw,
        ha_ws_url=url.replace("http", "ws", 1) + "/api/websocket",
        ha_token=token,
        llm_key=env.get("MAJORDOMO_LLM_KEY") or None,
    )


def load_addon(path: str | Path, env: dict[str, str] | None = None) -> Config:
    """Load the options a Home Assistant add-on gets in /data/options.json.

    The add-on schema has no free-form maps, so persons and rooms arrive as
    lists and the TTS options as separate fields.
    """
    env = dict(os.environ if env is None else env)
    opts = _drop_none(json.loads(Path(path).read_text()))
    token = env.get("SUPERVISOR_TOKEN")
    if not token:
        raise ValueError("SUPERVISOR_TOKEN is not set; is homeassistant_api enabled?")
    tts = dict(opts.get("tts") or {})
    tts_options = {k: tts.pop(k) for k in ("voice", "speaker") if tts.get(k)}
    raw = {
        **opts,
        "tts": {**tts, "options": tts_options},
        "timezone": opts.get("timezone") or env.get("TZ") or "Europe/Berlin",
        "persons": {p["entity"]: p["name"] for p in opts.get("persons") or []},
        "rooms": {
            r["name"]: {k: v for k, v in r.items() if k != "name"}
            for r in opts.get("rooms") or []
        },
    }
    return _build(
        raw,
        ha_ws_url="ws://supervisor/core/websocket",
        ha_token=token,
        llm_key=(opts.get("llm") or {}).get("key") or None,
    )


def _drop_none(value: Any) -> Any:
    """Remove null values so an unset optional option falls back to its default."""
    if isinstance(value, dict):
        return {k: _drop_none(v) for k, v in value.items() if v is not None}
    if isinstance(value, list):
        return [_drop_none(v) for v in value]
    return value


def _build(raw: dict[str, Any], ha_ws_url: str, ha_token: str, llm_key: str | None) -> Config:
    llm = raw.get("llm", {})
    tts = raw.get("tts", {})
    quiet = raw.get("quiet_hours") or {}
    battery = raw.get("battery") or {}
    car = raw.get("car") or {}
    return Config(
        ha_ws_url=ha_ws_url,
        ha_token=ha_token,
        llm_url=llm["url"],
        llm_key=llm_key,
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
        facts={k: v for k, v in (raw.get("facts") or {}).items() if v},
    )
