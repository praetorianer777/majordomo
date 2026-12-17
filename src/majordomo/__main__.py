from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import aiohttp

from . import config as config_mod
from .butler import Butler
from .ha import HomeAssistant
from .house import House, Utterance

log = logging.getLogger("majordomo")


def _timestamp(value: str | None) -> float | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value).timestamp()
    except ValueError:
        return None


async def speaker(
    queue: asyncio.Queue[Utterance],
    ha: HomeAssistant,
    butler: Butler,
    cfg: config_mod.Config,
) -> None:
    while True:
        utterance = await queue.get()
        try:
            line = await butler.phrase(utterance.fact, utterance.audience)
            log.info("[%s] %s", utterance.room, line)
            await ha.speak(
                cfg.tts_engine,
                utterance.media_player,
                line,
                cfg.tts_language,
                cfg.tts_options,
            )
        except Exception:
            log.exception("Could not speak %r", utterance)
        finally:
            queue.task_done()


async def run_once(
    cfg: config_mod.Config,
    session: aiohttp.ClientSession,
    butler: Butler,
    dry_run: bool,
) -> None:
    tz = ZoneInfo(cfg.timezone)
    ha = HomeAssistant(session, cfg.ha_ws_url, cfg.ha_token)
    house = House(cfg)
    queue: asyncio.Queue[Utterance] = asyncio.Queue(maxsize=5)
    await ha.connect(cfg.watched_entities())
    try:
        states = await ha.get_states()
        last_changed = {
            s["entity_id"]: _timestamp(s.get("last_changed")) or time.time()
            for s in states
        }
        house.prime(states, time.time(), last_changed)
        missing = sorted(e for e in cfg.watched_entities() if e not in house.states)
        if missing:
            log.warning("Entities not found in Home Assistant: %s", ", ".join(missing))

        async def emit(utterances: list[Utterance]) -> None:
            for u in utterances:
                if dry_run:
                    log.info("[dry-run] would speak in %s about: %s", u.room, u.fact)
                elif queue.full():
                    log.warning("Speech queue full, dropping %r", u)
                else:
                    queue.put_nowait(u)

        async def ticker() -> None:
            while True:
                await asyncio.sleep(30)
                await emit(house.tick(time.time(), datetime.now(tz)))

        async def listener() -> None:
            while True:
                change = await ha.changes.get()
                await emit(house.on_change(change, time.time(), datetime.now(tz)))

        tasks = [
            asyncio.create_task(ticker()),
            asyncio.create_task(listener()),
            asyncio.create_task(speaker(queue, ha, butler, cfg)),
        ]
        try:
            await ha.wait_closed()
        finally:
            for t in tasks:
                t.cancel()
    finally:
        await ha.close()


async def run(cfg: config_mod.Config, dry_run: bool) -> None:
    async with aiohttp.ClientSession() as session:
        butler = Butler(
            session, cfg.llm_url, cfg.llm_key, cfg.llm_timeout_s, cfg.llm_temperature
        )
        backoff = 5
        while True:
            try:
                await run_once(cfg, session, butler, dry_run)
                backoff = 5
            except (
                aiohttp.ClientError,
                ConnectionError,
                TimeoutError,
                RuntimeError,
            ) as exc:
                log.warning("Connection lost: %s", exc)
            log.info("Reconnecting in %s s", backoff)
            await asyncio.sleep(backoff)
            backoff = min(backoff * 2, 300)


async def say(cfg: config_mod.Config, fact: str, room: str) -> None:
    media_player = next(r.media_player for r in cfg.rooms if r.name == room)
    async with aiohttp.ClientSession() as session:
        butler = Butler(
            session, cfg.llm_url, cfg.llm_key, cfg.llm_timeout_s, cfg.llm_temperature
        )
        line = await butler.phrase(fact, "den Anwesenden")
        print(line)
        ha = HomeAssistant(session, cfg.ha_ws_url, cfg.ha_token)
        await ha.connect(set())
        try:
            await ha.speak(
                cfg.tts_engine, media_player, line, cfg.tts_language, cfg.tts_options
            )
        finally:
            await ha.close()


def main() -> None:
    parser = argparse.ArgumentParser(prog="majordomo")
    parser.add_argument(
        "--config", default=os.environ.get("MAJORDOMO_CONFIG", "config.yaml")
    )
    parser.add_argument(
        "--addon-options",
        metavar="PATH",
        help="read Home Assistant add-on options (e.g. /data/options.json) "
        "instead of --config",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="log what would be said instead of speaking",
    )
    parser.add_argument(
        "--say", metavar="FACT", help="phrase one fact, speak it once and exit"
    )
    parser.add_argument(
        "--room", help="room for --say (default: first configured room)"
    )
    args = parser.parse_args()
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    if args.addon_options:
        cfg = config_mod.load_addon(args.addon_options)
        dry_run = args.dry_run or bool(
            json.loads(Path(args.addon_options).read_text()).get("dry_run")
        )
    else:
        cfg = config_mod.load(args.config)
        dry_run = args.dry_run
    if args.say:
        if not cfg.rooms:
            parser.error("--say needs at least one configured room")
        asyncio.run(say(cfg, args.say, args.room or cfg.rooms[0].name))
    else:
        asyncio.run(run(cfg, dry_run))


if __name__ == "__main__":
    main()
