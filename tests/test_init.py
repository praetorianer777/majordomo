import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from homeassistant.config_entries import SOURCE_USER, ConfigSubentryData
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_mock_service,
)

from custom_components.majordomo.const import DOMAIN

OPTIONS = {
    "llm_url": "http://llm/v1/chat/completions",
    "tts_entity": "tts.piper",
    "tts_language": "de_DE",
    "tts_voice": "thorsten",
    "llm_timeout_s": 30,
    "llm_temperature": 0.7,
    "event_ttl_s": 10800,
    "min_gap_s": 45,
    "battery_full_at": 99.5,
    "car_connected": "binary_sensor.car",
}

ROOM = {
    "presence": "binary_sensor.bath",
    "media_player": "media_player.bath",
    "min_absence_s": 0,
    "greeting_cooldown_s": 900,
    "remark_chance": 1.0,
}

CAR_FACT = "Das Auto wurde an die Wallbox angesteckt."


async def _wait_for(condition, timeout=2.0):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while not condition():
        assert loop.time() < deadline, "condition not met in time"
        await asyncio.sleep(0.01)


async def test_user_flow_creates_entry_with_defaults(hass: HomeAssistant) -> None:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    with patch("custom_components.majordomo.async_setup_entry", return_value=True):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                "llm_url": "http://llm/v1/chat/completions",
                "tts_entity": "tts.piper",
                "tts_language": "de_DE",
            },
        )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["options"]["llm_url"] == "http://llm/v1/chat/completions"
    assert result["options"]["min_gap_s"] == 45


async def test_room_subentry_takes_its_title_from_the_name(hass: HomeAssistant) -> None:
    entry = MockConfigEntry(domain=DOMAIN, options=OPTIONS)
    entry.add_to_hass(hass)
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "room"), context={"source": SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    result = await hass.config_entries.subentries.async_configure(
        result["flow_id"], {"name": "Bad", **ROOM}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    (subentry,) = entry.subentries.values()
    assert subentry.title == "Bad"
    assert subentry.data["presence"] == "binary_sensor.bath"
    assert "name" not in subentry.data


@pytest.fixture
async def setup(hass: HomeAssistant):
    hass.states.async_set("binary_sensor.bath", "off")
    hass.states.async_set("binary_sensor.car", "off")
    speak = async_mock_service(hass, "tts", "speak")
    entry = MockConfigEntry(
        domain=DOMAIN,
        options=OPTIONS,
        subentries_data=[
            ConfigSubentryData(data=ROOM, subentry_type="room", title="Bad", unique_id=None),
            ConfigSubentryData(
                data={"person": "person.max", "address": "Herr Max"},
                subentry_type="person",
                title="Herr Max",
                unique_id=None,
            ),
        ],
    )
    entry.add_to_hass(hass)
    with patch(
        "custom_components.majordomo.butler.Butler.phrase",
        AsyncMock(return_value="Sehr wohl."),
    ) as phrase:
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        yield entry, speak, phrase


async def test_waiting_event_is_spoken_on_arrival(hass: HomeAssistant, setup) -> None:
    entry, speak, phrase = setup
    hass.states.async_set("binary_sensor.car", "on")
    await hass.async_block_till_done()
    assert speak == []

    hass.states.async_set("binary_sensor.bath", "on")
    await hass.async_block_till_done()
    await _wait_for(lambda: speak)

    phrase.assert_awaited_once_with(CAR_FACT, "den Anwesenden")
    assert speak[0].data == {
        "entity_id": "tts.piper",
        "media_player_entity_id": "media_player.bath",
        "message": "Sehr wohl.",
        "language": "de_DE",
        "options": {"voice": "thorsten"},
    }
    await _wait_for(
        lambda: hass.states.get("sensor.friedrich_last_said").state == "Sehr wohl."
    )


async def test_speech_switch_off_only_logs(hass: HomeAssistant, setup) -> None:
    _, speak, phrase = setup
    await hass.services.async_call(
        "switch", "turn_off", {"entity_id": "switch.friedrich_speech"}, blocking=True
    )
    hass.states.async_set("binary_sensor.car", "on")
    hass.states.async_set("binary_sensor.bath", "on")
    await hass.async_block_till_done()
    await asyncio.sleep(0.05)
    assert speak == []
    phrase.assert_not_awaited()


async def test_say_service_returns_the_line(hass: HomeAssistant, setup) -> None:
    _, speak, _ = setup
    response = await hass.services.async_call(
        DOMAIN, "say", {"fact": "Der Trockner ist fertig."}, blocking=True, return_response=True
    )
    assert response == {"text": "Sehr wohl."}
    assert speak[0].data["media_player_entity_id"] == "media_player.bath"


async def test_person_home_alone_is_addressed(hass: HomeAssistant, setup) -> None:
    _, speak, phrase = setup
    hass.states.async_set("person.max", "home")
    await hass.services.async_call(DOMAIN, "say", {"fact": "x"}, blocking=True)
    phrase.assert_awaited_once_with("x", "Herr Max")


async def test_unload(hass: HomeAssistant, setup) -> None:
    entry, _, _ = setup
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()


async def test_adding_a_room_reloads_the_config(hass: HomeAssistant, setup) -> None:
    entry, _, _ = setup
    result = await hass.config_entries.subentries.async_init(
        (entry.entry_id, "room"), context={"source": SOURCE_USER}
    )
    await hass.config_entries.subentries.async_configure(
        result["flow_id"],
        {**ROOM, "name": "Küche", "presence": "binary_sensor.kitchen", "media_player": "media_player.kitchen"},
    )
    await hass.async_block_till_done()
    assert [r.name for r in entry.runtime_data.config.rooms] == ["Bad", "Küche"]
