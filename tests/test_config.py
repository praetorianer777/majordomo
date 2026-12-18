import json

import pytest

from majordomo.config import load_addon


def write_options(tmp_path, **overrides):
    opts = {
        "dry_run": True,
        "llm": {"url": "http://llm/v1/chat/completions", "key": "", "timeout_s": 30, "temperature": 0.7},
        "tts": {"engine": "tts.piper", "language": "de_DE", "voice": "thorsten", "speaker": "disgusted"},
        "quiet_hours": {"start": "22:30", "end": "06:30"},
        "persons": [{"entity": "person.max", "name": "Herr Max"}],
        "rooms": [
            {"name": "bathroom", "presence": "binary_sensor.bath", "media_player": "media_player.bath", "remark_chance": 0.5}
        ],
        "event_ttl_s": 10800,
        "min_gap_s": 45,
        "appliances": [
            {"name": "Der Trockner", "power": "sensor.dryer", "running_above_w": 50, "running_for_s": 180, "idle_below_w": 5, "idle_for_s": 120}
        ],
        "battery": {"soc": "sensor.soc"},
        "car": {},
        "facts": {"weather": "weather.home"},
    }
    opts.update(overrides)
    path = tmp_path / "options.json"
    path.write_text(json.dumps(opts))
    return path


def test_addon_options_map_to_config(tmp_path):
    cfg = load_addon(write_options(tmp_path), env={"SUPERVISOR_TOKEN": "s", "TZ": "Europe/Vienna"})
    assert cfg.ha_ws_url == "ws://supervisor/core/websocket"
    assert cfg.ha_token == "s"
    assert cfg.llm_key is None
    assert cfg.tts_options == {"voice": "thorsten", "speaker": "disgusted"}
    assert cfg.timezone == "Europe/Vienna"
    assert cfg.persons == {"person.max": "Herr Max"}
    assert cfg.rooms[0].name == "bathroom"
    assert cfg.rooms[0].remark_chance == 0.5
    assert cfg.rooms[0].min_absence_s == 600
    assert cfg.appliances[0].power == "sensor.dryer"
    assert cfg.battery_soc == "sensor.soc"
    assert cfg.battery_full_at == 99.5
    assert cfg.car_connected is None
    assert cfg.facts == {"weather": "weather.home"}


def test_addon_without_optional_tts_fields(tmp_path):
    path = write_options(tmp_path, tts={"engine": "tts.piper", "language": "de_DE"}, llm={"url": "http://llm", "key": "k"})
    cfg = load_addon(path, env={"SUPERVISOR_TOKEN": "s"})
    assert cfg.tts_options == {}
    assert cfg.llm_key == "k"


def test_addon_requires_supervisor_token(tmp_path):
    with pytest.raises(ValueError, match="SUPERVISOR_TOKEN"):
        load_addon(write_options(tmp_path), env={})


def test_addon_null_options_use_defaults(tmp_path):
    path = write_options(
        tmp_path,
        llm={"url": "http://llm", "key": None, "timeout_s": None},
        rooms=[{"name": "bathroom", "presence": "binary_sensor.bath", "media_player": "media_player.bath", "min_absence_s": None}],
        battery={"soc": None, "full_at": None},
    )
    cfg = load_addon(path, env={"SUPERVISOR_TOKEN": "s"})
    assert cfg.llm_timeout_s == 30
    assert cfg.rooms[0].min_absence_s == 600
    assert cfg.battery_soc is None
    assert cfg.battery_full_at == 99.5
