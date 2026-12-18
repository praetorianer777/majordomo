from __future__ import annotations

from homeassistant.components.sensor import SensorEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import MajordomoConfigEntry
from .entity import MajordomoEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: MajordomoConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    async_add_entities([LastLineSensor(entry)])


class LastLineSensor(MajordomoEntity, SensorEntity):
    _attr_translation_key = "last_line"

    def __init__(self, entry: MajordomoConfigEntry) -> None:
        super().__init__(entry, "last_line")

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self.majordomo.async_add_listener(self.async_write_ha_state))

    @property
    def native_value(self) -> str | None:
        line = self.majordomo.last_line
        # State values are capped at 255 characters.
        return line[:255] if line else None
