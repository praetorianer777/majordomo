from typing import Final

DOMAIN: Final = "majordomo"

CONF_LLM_URL: Final = "llm_url"
CONF_LLM_KEY: Final = "llm_key"
CONF_LLM_TIMEOUT: Final = "llm_timeout_s"
CONF_LLM_TEMPERATURE: Final = "llm_temperature"
CONF_TTS_ENTITY: Final = "tts_entity"
CONF_TTS_LANGUAGE: Final = "tts_language"
CONF_TTS_VOICE: Final = "tts_voice"
CONF_TTS_SPEAKER: Final = "tts_speaker"
CONF_QUIET_START: Final = "quiet_start"
CONF_QUIET_END: Final = "quiet_end"
CONF_EVENT_TTL: Final = "event_ttl_s"
CONF_MIN_GAP: Final = "min_gap_s"
CONF_BATTERY_SOC: Final = "battery_soc"
CONF_BATTERY_FULL_AT: Final = "battery_full_at"
CONF_CAR_CONNECTED: Final = "car_connected"

FACT_KEYS: Final = ("weather", "pv_power", "home_power", "grid_price", "pc_power")

SUBENTRY_ROOM: Final = "room"
SUBENTRY_APPLIANCE: Final = "appliance"
SUBENTRY_PERSON: Final = "person"

CONF_PRESENCE: Final = "presence"
CONF_MEDIA_PLAYER: Final = "media_player"
CONF_MIN_ABSENCE: Final = "min_absence_s"
CONF_GREETING_COOLDOWN: Final = "greeting_cooldown_s"
CONF_REMARK_CHANCE: Final = "remark_chance"

CONF_POWER: Final = "power"
CONF_RUNNING_ABOVE: Final = "running_above_w"
CONF_RUNNING_FOR: Final = "running_for_s"
CONF_IDLE_BELOW: Final = "idle_below_w"
CONF_IDLE_FOR: Final = "idle_for_s"

CONF_PERSON: Final = "person"
CONF_ADDRESS: Final = "address"

DEFAULTS: Final = {
    CONF_LLM_TIMEOUT: 30,
    CONF_LLM_TEMPERATURE: 0.7,
    CONF_TTS_LANGUAGE: "de_DE",
    CONF_EVENT_TTL: 10800,
    CONF_MIN_GAP: 45,
    CONF_BATTERY_FULL_AT: 99.5,
}

SERVICE_SAY: Final = "say"
