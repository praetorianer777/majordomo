from __future__ import annotations

from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    ConfigSubentryFlow,
    OptionsFlow,
    SubentryFlowResult,
)
from homeassistant.core import callback
from homeassistant.helpers.selector import (
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
    TimeSelector,
)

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
    DOMAIN,
    SUBENTRY_APPLIANCE,
    SUBENTRY_PERSON,
    SUBENTRY_ROOM,
)

CONF_NAME = "name"
EXAMPLE_LLM_URL = "http://llm.local:8080/v1/chat/completions"


def _entity(domain: str | list[str], device_class: str | None = None) -> EntitySelector:
    config = EntitySelectorConfig(domain=domain)
    if device_class:
        config["device_class"] = device_class
    return EntitySelector(config)


def _number(minimum: float, maximum: float, step: float, unit: str | None = None) -> NumberSelector:
    config = NumberSelectorConfig(min=minimum, max=maximum, step=step, mode=NumberSelectorMode.BOX)
    if unit:
        config["unit_of_measurement"] = unit
    return NumberSelector(config)


TEXT = TextSelector()
SECONDS = _number(0, 86400, 1, "s")

BASICS_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_LLM_URL): TextSelector(TextSelectorConfig(type=TextSelectorType.URL)),
        vol.Optional(CONF_LLM_KEY): TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD)),
        vol.Required(CONF_TTS_ENTITY): _entity("tts"),
        vol.Required(CONF_TTS_LANGUAGE, default=DEFAULTS[CONF_TTS_LANGUAGE]): TEXT,
        vol.Optional(CONF_TTS_VOICE): TEXT,
        vol.Optional(CONF_TTS_SPEAKER): TEXT,
    }
)

SETTINGS_SCHEMA = BASICS_SCHEMA.extend(
    {
        vol.Required(CONF_LLM_TIMEOUT): _number(1, 300, 1, "s"),
        vol.Required(CONF_LLM_TEMPERATURE): _number(0, 2, 0.05),
        vol.Optional(CONF_QUIET_START): TimeSelector(),
        vol.Optional(CONF_QUIET_END): TimeSelector(),
        vol.Required(CONF_EVENT_TTL): SECONDS,
        vol.Required(CONF_MIN_GAP): SECONDS,
        vol.Optional(CONF_BATTERY_SOC): _entity("sensor", "battery"),
        vol.Required(CONF_BATTERY_FULL_AT): _number(0, 100, 0.5, "%"),
        vol.Optional(CONF_CAR_CONNECTED): _entity("binary_sensor"),
        vol.Optional("fact_weather"): _entity("weather"),
        vol.Optional("fact_pv_power"): _entity("sensor", "power"),
        vol.Optional("fact_home_power"): _entity("sensor", "power"),
        vol.Optional("fact_grid_price"): _entity("sensor"),
        vol.Optional("fact_pc_power"): _entity("sensor", "power"),
    }
)

ROOM_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TEXT,
        vol.Required(CONF_PRESENCE): _entity("binary_sensor"),
        vol.Required(CONF_MEDIA_PLAYER): _entity("media_player"),
        vol.Required(CONF_MIN_ABSENCE, default=600): SECONDS,
        vol.Required(CONF_GREETING_COOLDOWN, default=900): SECONDS,
        vol.Required(CONF_REMARK_CHANCE, default=0.8): _number(0, 1, 0.05),
    }
)

APPLIANCE_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): TEXT,
        vol.Required(CONF_POWER): _entity("sensor", "power"),
        vol.Required(CONF_RUNNING_ABOVE, default=10): _number(0, 10000, 1, "W"),
        vol.Required(CONF_RUNNING_FOR, default=300): SECONDS,
        vol.Required(CONF_IDLE_BELOW, default=3): _number(0, 10000, 0.5, "W"),
        vol.Required(CONF_IDLE_FOR, default=180): SECONDS,
    }
)

PERSON_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_PERSON): _entity("person"),
        vol.Required(CONF_ADDRESS): TEXT,
    }
)


class MajordomoConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(
                title="Friedrich", data={}, options={**DEFAULTS, **user_input}
            )
        return self.async_show_form(
            step_id="user",
            data_schema=BASICS_SCHEMA,
            description_placeholders={"example_url": EXAMPLE_LLM_URL},
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return MajordomoOptionsFlow()

    @classmethod
    @callback
    def async_get_supported_subentry_types(
        cls, config_entry: ConfigEntry
    ) -> dict[str, type[ConfigSubentryFlow]]:
        return {
            SUBENTRY_ROOM: RoomFlow,
            SUBENTRY_APPLIANCE: ApplianceFlow,
            SUBENTRY_PERSON: PersonFlow,
        }


class MajordomoOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data=user_input)
        return self.async_show_form(
            step_id="init",
            data_schema=self.add_suggested_values_to_schema(
                SETTINGS_SCHEMA, {**DEFAULTS, **self.config_entry.options}
            ),
        )


class _NamedSubentryFlow(ConfigSubentryFlow):
    """A subentry whose title is the name the user typed (room, appliance)."""

    schema: vol.Schema

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        if user_input is not None:
            data = dict(user_input)
            title = data.pop(CONF_NAME)
            return self.async_create_entry(title=title, data=data)
        return self.async_show_form(step_id="user", data_schema=self.schema)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            data = dict(user_input)
            title = data.pop(CONF_NAME)
            return self.async_update_and_abort(
                self._get_entry(), subentry, title=title, data=data
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                self.schema, {CONF_NAME: subentry.title, **subentry.data}
            ),
        )


class RoomFlow(_NamedSubentryFlow):
    schema = ROOM_SCHEMA


class ApplianceFlow(_NamedSubentryFlow):
    schema = APPLIANCE_SCHEMA


class PersonFlow(ConfigSubentryFlow):
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> SubentryFlowResult:
        if user_input is not None:
            return self.async_create_entry(title=user_input[CONF_ADDRESS], data=user_input)
        return self.async_show_form(step_id="user", data_schema=PERSON_SCHEMA)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> SubentryFlowResult:
        subentry = self._get_reconfigure_subentry()
        if user_input is not None:
            return self.async_update_and_abort(
                self._get_entry(), subentry, title=user_input[CONF_ADDRESS], data=user_input
            )
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(PERSON_SCHEMA, subentry.data),
        )
