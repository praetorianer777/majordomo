"""Friedrich, a sarcastic butler who comments on the house through text to speech."""

from __future__ import annotations

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import (
    HomeAssistant,
    ServiceCall,
    ServiceResponse,
    SupportsResponse,
)
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .const import DOMAIN, SERVICE_SAY
from .model import build_config
from .runtime import Majordomo

PLATFORMS = [Platform.SENSOR, Platform.SWITCH]

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

type MajordomoConfigEntry = ConfigEntry[Majordomo]

SAY_SCHEMA = vol.Schema(
    {
        vol.Required("fact"): cv.string,
        vol.Optional("room"): cv.string,
    }
)


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    async def say(call: ServiceCall) -> ServiceResponse:
        entries = hass.config_entries.async_loaded_entries(DOMAIN)
        if not entries:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="not_loaded"
            )
        majordomo: Majordomo = entries[0].runtime_data
        rooms = majordomo.config.rooms
        wanted = call.data.get("room")
        room = next((r for r in rooms if r.name == wanted), None) if wanted else (rooms[0] if rooms else None)
        if room is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_room",
                translation_placeholders={"room": wanted or ""},
            )
        line = await majordomo.say(call.data["fact"], room.media_player)
        return {"text": line}

    hass.services.async_register(
        DOMAIN, SERVICE_SAY, say, schema=SAY_SCHEMA, supports_response=SupportsResponse.OPTIONAL
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: MajordomoConfigEntry) -> bool:
    config = build_config(
        entry.options,
        [(s.subentry_type, s.title, s.data) for s in entry.subentries.values()],
    )
    entry.runtime_data = Majordomo(hass, config)
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.runtime_data.async_start(entry)
    entry.async_on_unload(entry.add_update_listener(_async_reload))
    return True


async def _async_reload(hass: HomeAssistant, entry: MajordomoConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: MajordomoConfigEntry) -> bool:
    return await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
