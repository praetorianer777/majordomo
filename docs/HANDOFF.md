# Status and handoff

State as of 2026-12-18. Open work is tracked as GitHub issues; this page
explains how things got the way they are.

## Where it stands

- majordomo is a **Home Assistant integration** (`custom_components/majordomo`),
  set up through the UI with entity pickers: rooms, appliances and persons are
  subentries, everything else is in the options. It replaced a short-lived
  add-on (v0.1.0), because add-on options cannot offer entity suggestions.
- Before that, the standalone service worked end to end against the real
  Home Assistant: a spoken test reached the bathroom display and was heard,
  and a dry run found every configured entity.
- The integration is **not installed yet**. Tests run against Home Assistant
  2026.10 (`pytest-homeassistant-custom-component`), and hassfest passes.

## Decisions

- **Persona:** Friedrich, a dry, slightly annoyed, sarcastic butler who uses
  "Sie" with everyone. A grumpy caretaker and an over-eager intern were tried
  and rejected.
- **Where he speaks:** only in rooms with a presence sensor, because only
  there do we know someone is listening. Today that is the bathroom only.
- **When:** on the first presence detection after the room was empty, plus
  events (washer or dryer done, house battery full, car plugged in). Events
  wait for the next arrival when nobody is in a room. Quiet hours are
  22:30–06:30.
- **Safety:** `tts.speak` is the only service the integration calls. Home
  Assistant exposes switches it must never toggle. Running inside Home
  Assistant it technically could, so there is no hard allowlist any more;
  the add-on's Supervisor token had the same reach.

## What we learned about the 9B model

Tested with Qwen3.5 9B (IQ4_XS) on llama.cpp, thinking disabled:

- Given the whole house state, it mixes facts up and attributes them to the
  wrong person. **One fact per utterance** fixes that.
- Two few-shot examples in the persona's tone keep the character stable.
- It misreads numbers, for example 93 % as "neunundneunzig". Replies are
  therefore checked: every number must appear in the fact, otherwise the
  reply is regenerated once, then a plain fallback sentence is used.

## Speaker: Shelly Wall Display

- The official Shelly integration's media player rejects `tts.speak` with
  "Unsupported media ID". The
  [ha-wall-display-plus](https://github.com/n-schilling/ha-wall-display-plus)
  integration is installed and provides a working speaker entity.
- Its raw RPC, for reference: `Media.PutMedia {filename, type: "ALERT",
  data: <base64>, append, last: true}`, then `Media.Reload`, `Media.List`,
  `Media.MediaPlayer.PlayAlert {id}`. Without `last: true` the upload never
  shows up.
- The built-in speaker is quiet even at 100 % (display volume 10/10,
  announcement volume 100). An external speaker is planned.

## Voice

- Six Piper voices were compared on the display. The best fit is
  `de_DE-thorsten_emotional-medium` with speaker `disgusted`.
- Its prosody is flat. Rewriting the text into short sentences with pauses
  did **not** help noticeably.
- **Chatterbox Multilingual** (German, has an emotion exaggeration control)
  was rendered on a desktop RX 9070 with ROCm PyTorch. The measurements are
  in issue #2: about **2× slower than real time** (6 s of audio takes about
  12 s) and about **3.3 GiB peak VRAM**. Live greetings are therefore
  impossible; it would only work with pre-rendering (#3), and it does not
  fit on the 2070. Listening verdict: still pending.
- Setup notes for Chatterbox:
  - Use Python 3.11 with ROCm PyTorch from the `rocm6.4` index.
  - Install `chatterbox-tts` with `--no-deps`, then its dependencies without
    the torch pins.
  - `setuptools<81` is needed, because the Perth watermarker imports
    `pkg_resources`.
  - Save audio with `soundfile`, because `torchaudio.save` requires
    torchcodec.

## Hardware constraints for a better TTS

- The always-on LLM host has an RTX 2070 with 8 GB, of which about 7.7 GB is
  used: llama-server about 6 GB and whisper-server (large-v3) about 1.7 GB.
  About 500 MB is free, too little for Chatterbox (an estimated 2–3 GB, not
  measured).
- Ways to free VRAM: switch Whisper to `large-v3-turbo` (roughly 0.8–1 GB
  saved), or lower llama-server's `-c` from 32k to 16k. The server uses a
  unified KV cache (4 slots share one 32k pool), so lowering the number of
  slots saves nothing; only `-c` does.
- An Intel N100 iGPU is not a realistic target. Its CPU would be far slower
  than real time.
- **Pre-rendering** would make a slow TTS usable: keep a few greetings with
  current facts rendered ahead and refresh them in the background. Events can
  tolerate a delay anyway.

## Next steps

1. **Install the integration** through the Marketplace and set it up.
2. Tune it with the household (#1).
3. Decide on the TTS from the Chatterbox listening test (#2). Pre-render only
   if Chatterbox wins (#3, #4).
4. More variety (#6) and more rooms (#5) when presence sensors arrive.

Pushing to `main` is blocked by a local hook: changes go through a branch and
a pull request.
