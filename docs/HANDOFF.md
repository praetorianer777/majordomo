# Status and handoff

State as of 2026-12-17. Open work is tracked as GitHub issues; this page
explains how things got the way they are.

## Where it stands

- The service works end to end: a `majordomo --say` test went from the LLM
  through `tts.speak` to the bathroom display speaker and was heard.
- A 45-second `--dry-run` against the real Home Assistant connected and found
  every configured entity.
- It is **not deployed yet**. The plan is its own container (`compose.yaml`)
  with a dedicated Home Assistant token in `.env`.
- 14 unit tests cover the decision logic (`tests/test_house.py`).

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
- **Safety:** the Home Assistant client can only call `tts.speak`. Home
  Assistant exposes switches that this service must never toggle.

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
- Next candidate: **Chatterbox Multilingual** (German, has an emotion
  exaggeration control). An evaluation on a desktop RX 9070 with ROCm PyTorch
  was started; no samples have been judged yet.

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
