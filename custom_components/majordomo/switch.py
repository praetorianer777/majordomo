from __future__ import annotations

from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.const import STATE_OFF
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.restore_state import RestoreEntity

from . import MajordomoConfigEntry
from .entity import MajordomoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MajordomoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([SpeechSwitch(entry)])


class SpeechSwitch(MajordomoEntity, SwitchEntity, RestoreEntity):
    """Off means Friedrich only logs what he would have said."""

    _attr_translation_key = "speech"

    def __init__(self, entry: MajordomoConfigEntry) -> None:
        super().__init__(entry, "speech")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        last = await self.async_get_last_state()
        self.majordomo.speech_enabled = last is None or last.state != STATE_OFF

    @property
    def is_on(self) -> bool:
        return self.majordomo.speech_enabled

    async def async_turn_on(self, **kwargs: Any) -> None:
        self.majordomo.speech_enabled = True
        self.async_write_ha_state()

    async def async_turn_off(self, **kwargs: Any) -> None:
        self.majordomo.speech_enabled = False
        self.async_write_ha_state()
