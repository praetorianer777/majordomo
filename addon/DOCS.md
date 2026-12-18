# majordomo

Friedrich, a dry and slightly annoyed butler, comments on the house. A local
LLM phrases what he says and Home Assistant's text to speech speaks it. He
only speaks in rooms with a presence sensor: on arrival, and when the washer
or dryer is done, the house battery is full or the car is plugged in.

## Setup

1. Start with **Dry run** on. The log shows what Friedrich would say and warns
   about entities that do not exist.
2. Fill in the LLM endpoint (OpenAI-compatible, e.g. llama.cpp's server) and
   the TTS entity and voice.
3. Add persons, rooms, appliances and the optional battery, car and fact
   sensors. In YAML mode it looks like this:

```yaml
persons:
  - entity: person.max
    name: Herr Max
rooms:
  - name: bathroom
    presence: binary_sensor.bathroom_occupancy
    media_player: media_player.bathroom_display
    min_absence_s: 600
    greeting_cooldown_s: 900
    remark_chance: 0.8
appliances:
  - name: Der Trockner
    power: sensor.dryer_power
    running_above_w: 50
    running_for_s: 180
    idle_below_w: 5
    idle_for_s: 120
battery:
  soc: sensor.house_battery_soc
  full_at: 99.5
car:
  connected: binary_sensor.wallbox_connected
  range: sensor.car_range
facts:
  weather: weather.forecast_home
  pv_power: sensor.pv_power
```

4. Turn **Dry run** off and restart the add-on.

## Permissions

The add-on talks to Home Assistant through the Supervisor, so it needs no
long-lived token. Its client refuses every service call except `tts.speak`.
