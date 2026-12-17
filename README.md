# majordomo

Friedrich, a dry and slightly annoyed butler, lives in the house. He watches
Home Assistant and comments on what happens, phrased by a local LLM and spoken
through Home Assistant's text to speech.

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
- The Home Assistant client can only call `tts.speak`. Any other service call
  raises `ServiceNotAllowed`.
- When the LLM is unreachable the fallback sentence is spoken instead.

## Running

### As a Home Assistant app (add-on)

Home Assistant calls add-ons "apps" since 2026.2. Add this repository under
*Settings → Apps → Install app → ⋮ → Repositories*, install **majordomo** and
configure it in the app's *Configuration* tab. It is not a Marketplace (HACS)
item: the Marketplace only carries integrations, cards and themes. See [addon/DOCS.md](addon/DOCS.md).

The add-on is built from the release tag `v<version>` of `addon/config.yaml`,
so a release bumps the version in `addon/config.yaml` and `pyproject.toml`
and pushes the matching tag.

### As a container

```sh
cp config.example.yaml config.yaml   # set entities, rooms, voice
cp .env.example .env                 # MAJORDOMO_HA_TOKEN, MAJORDOMO_LLM_KEY
docker compose up -d --build
```

Try it without speaking:

```sh
majordomo --dry-run                  # logs what would be said
majordomo --say "Der Trockner ist fertig." --room bathroom   # speaks once
```

The LLM endpoint must be OpenAI-compatible (`/v1/chat/completions`, e.g.
llama.cpp's server). For a Shelly Wall Display as speaker, the
[ha-wall-display-plus](https://github.com/n-schilling/ha-wall-display-plus)
integration provides a media player that accepts `tts.speak`.

## Status

See [docs/HANDOFF.md](docs/HANDOFF.md) for the current state, decisions and
learnings, and the GitHub issues for open work.

## Development

```sh
python -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```
