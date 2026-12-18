# majordomo

Friedrich, a dry and slightly annoyed butler, lives in the house. This Home
Assistant integration watches the house and comments on what happens, phrased
by a local LLM and spoken through Home Assistant's text to speech.

## What he says and when

- **Arrivals:** when a room's presence sensor turns on after the room was empty
  for `min_absence_s`, he greets whoever came in. If an event is waiting he
  tells it, otherwise he remarks on one random fact (weather, solar, grid price,
  the PC's power draw, the time) with probability `remark_chance`.
- **Events:** washer or dryer done (ran long enough, then idle), house battery
  full, car plugged in. An event is spoken right away in a room where someone
  is present; otherwise it waits for the next arrival and expires after
  `event_ttl_s`.
- **Never** during quiet hours, never more often than `min_gap_s` per room, and
  greetings no more often than `greeting_cooldown_s`.

Only rooms with a presence sensor get speech, because only there do we know
someone is listening.

## Design notes

- The LLM sees exactly one fact per utterance. Small models (tested with a 9B
  Qwen) mix facts up when given the whole house state.
- Every number in the reply must appear in the fact, otherwise the reply is
  regenerated once and then replaced by a plain fallback sentence.
- `tts.speak` is the only service the integration calls. Home Assistant
  exposes switches it must never touch; as code inside Home Assistant it is
  technically able to, so keep it that way.
- When the LLM is unreachable the fallback sentence is spoken instead.

## Installation

Add this repository as a custom repository in the **Marketplace** (formerly
HACS), category *Integration*, and install **Majordomo**. Alternatively copy
`custom_components/majordomo` into Home Assistant's `custom_components`
folder. Restart Home Assistant.

## Setup

1. *Settings → Devices & services → Add integration → Majordomo.* Enter the
   LLM endpoint (OpenAI-compatible `/v1/chat/completions`, e.g. llama.cpp's
   server), the TTS engine and, for Piper, voice and speaker.
2. On the integration's page add **rooms** (presence sensor and speaker),
   **appliances** (power sensor and thresholds) and **persons** (person and
   form of address). Every entity field offers suggestions.
3. *Configure* holds the remaining settings: quiet hours, event lifetime,
   minimum gap, house battery, car and the sensors for random remarks.

It creates a device *Friedrich* with:

- `switch.friedrich_speech`: off means he only logs what he would have said.
  Useful while tuning, or in automations to keep him quiet.
- `sensor.friedrich_last_said`: his last sentence.
- The action `majordomo.say` (fact, optional room): he phrases the fact in his
  words and speaks it; the response contains the text.

For a Shelly Wall Display as speaker, the
[ha-wall-display-plus](https://github.com/n-schilling/ha-wall-display-plus)
integration provides a media player that accepts `tts.speak`.

## Status

See [docs/HANDOFF.md](docs/HANDOFF.md) for the current state, decisions and
learnings, and the GitHub issues for open work.

## Development

The tests need `pytest-homeassistant-custom-component`, which pins a Home
Assistant release and currently requires Python 3.14:

```sh
pip install -r requirements_test.txt
pytest
```
