import random
from datetime import datetime, time

import pytest

from majordomo.butler import FALLBACK, clean, is_faithful
from majordomo.config import Appliance, Config, Room
from majordomo.detectors import ApplianceDetector
from majordomo.house import House, in_quiet_hours

DAY = datetime(2026, 12, 17, 15, 0)
NIGHT = datetime(2026, 12, 17, 23, 30)


def make_config(**overrides):
    base = dict(
        ha_ws_url="ws://ha/api/websocket",
        ha_token="t",
        llm_url="http://llm",
        llm_key=None,
        llm_timeout_s=5,
        llm_temperature=0.7,
        tts_engine="tts.piper",
        tts_language="de_DE",
        tts_options={},
        timezone="Europe/Berlin",
        quiet_start=time(22, 30),
        quiet_end=time(6, 30),
        persons={"person.a": "Herr A", "person.b": "Frau B"},
        rooms=[Room("bathroom", "binary_sensor.bath", "media_player.bath", min_absence_s=600, greeting_cooldown_s=900, remark_chance=1.0)],
        event_ttl_s=3600,
        min_gap_s=45,
        appliances=[Appliance("Waschmaschine", "sensor.washer", 10, 300, 3, 180)],
        battery_soc="sensor.soc",
        battery_full_at=99.5,
        car_connected="binary_sensor.car",
        facts={"weather": "weather.home"},
    )
    base.update(overrides)
    return Config(**base)


def state(entity, value, **attrs):
    return {"entity_id": entity, "state": value, "attributes": attrs}


@pytest.fixture
def house():
    h = House(make_config(), rng=random.Random(1))
    states = [
        state("binary_sensor.bath", "off"),
        state("person.a", "home"),
        state("person.b", "not_home"),
        state("sensor.soc", "93"),
        state("binary_sensor.car", "off"),
        state("weather.home", "cloudy", temperature=10.8),
    ]
    h.prime(states, now=10_000, last_changed={"binary_sensor.bath": 0})
    return h


def test_quiet_hours_wrap_midnight():
    assert in_quiet_hours(time(23, 0), time(22, 30), time(6, 30))
    assert in_quiet_hours(time(5, 0), time(22, 30), time(6, 30))
    assert not in_quiet_hours(time(12, 0), time(22, 30), time(6, 30))


def test_arrival_after_absence_greets_with_a_fact(house):
    out = house.on_change(state("binary_sensor.bath", "on"), 10_000, DAY)
    assert len(out) == 1
    assert out[0].media_player == "media_player.bath"
    assert out[0].audience == "Herr A"


def test_short_absence_is_not_an_arrival(house):
    house.on_change(state("binary_sensor.bath", "on"), 10_000, DAY)
    house.on_change(state("binary_sensor.bath", "off"), 10_100, DAY)
    assert house.on_change(state("binary_sensor.bath", "on"), 10_200, DAY) == []


def test_greeting_cooldown(house):
    house.on_change(state("binary_sensor.bath", "on"), 10_000, DAY)
    house.on_change(state("binary_sensor.bath", "off"), 10_010, DAY)
    assert house.on_change(state("binary_sensor.bath", "on"), 10_700, DAY) == []


def test_event_waits_for_someone_in_a_room(house):
    assert house.on_change(state("binary_sensor.car", "on"), 10_000, DAY) == []
    out = house.on_change(state("binary_sensor.bath", "on"), 10_050, DAY)
    assert out[0].fact == "Das Auto wurde an die Wallbox angesteckt."
    assert house.pending == []


def test_event_spoken_immediately_when_room_is_occupied(house):
    house.on_change(state("binary_sensor.bath", "on"), 10_000, DAY)
    out = house.on_change(state("sensor.soc", "100"), 10_100, DAY)
    assert [u.fact for u in out] == ["Der Hausakku ist voll geladen."]


def test_pending_events_expire(house):
    house.on_change(state("binary_sensor.car", "on"), 10_000, DAY)
    out = house.on_change(state("binary_sensor.bath", "on"), 10_000 + 3600, DAY)
    assert out and out[0].fact != "Das Auto wurde an die Wallbox angesteckt."


def test_nothing_is_said_at_night(house):
    assert house.on_change(state("binary_sensor.bath", "on"), 10_000, NIGHT) == []


def test_two_people_home_are_addressed_together(house):
    house.on_change(state("person.b", "home"), 10_000, DAY)
    out = house.on_change(state("binary_sensor.bath", "on"), 10_000, DAY)
    assert out[0].audience == "den Anwesenden"


def test_appliance_done_after_run_and_idle():
    d = ApplianceDetector(Appliance("Waschmaschine", "sensor.washer", 10, 300, 3, 180))
    assert d.update("2000", 0) is None
    assert d.update("500", 400) is None
    assert d.update("1", 500) is None
    assert d.tick(600) is None
    event = d.tick(700)
    assert event and event.fact == "Waschmaschine ist fertig."
    assert d.tick(900) is None


def test_short_power_blip_is_not_a_run():
    d = ApplianceDetector(Appliance("Trockner", "sensor.dryer", 50, 180, 5, 120))
    d.update("200", 0)
    d.update("2", 60)
    assert d.tick(1000) is None


def test_numbers_must_come_from_the_fact():
    assert is_faithful("Der Akku hat 93 Prozent.", "Akku bei 93 Prozent.")
    assert not is_faithful("Der Akku hat 99 Prozent.", "Akku bei 93 Prozent.")
    assert is_faithful("Es sind 10,8 Grad.", "Es sind 10.8 Grad.")


def test_clean_strips_markup_and_thinking():
    assert clean("<think>hm</think> **Guten Tag**, Herr A.") == "Guten Tag, Herr A."


def test_fallback_mentions_fact():
    assert "fertig" in FALLBACK.format(fact="Waschmaschine ist fertig.")
