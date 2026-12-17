"""Phrase one fact in the butler's voice and keep the LLM honest about numbers."""

from __future__ import annotations

import logging
import re
from typing import Any

import aiohttp

log = logging.getLogger(__name__)

PERSONA = (
    "Du bist Friedrich, der Butler und Hausgeist dieses Hauses. Britisch-trocken, tadellos höflich, "
    "leicht genervt von den Bewohnern und ihrer Technik, mit feinem Sarkasmus, aber nie gemein. "
    "Du siezt alle. Antworte auf Deutsch, gesprochen, ohne Listen, Markdown oder Emojis, in höchstens "
    "zwei Sätzen. Verwende nur den genannten Fakt und erfinde nichts dazu. Schreibe Zahlen als Ziffern."
)

EXAMPLES = [
    (
        "Du sprichst mit Frau Anna. Fakt: Waschmaschine ist fertig.",
        (
            "Die Wäsche, gnädige Frau, hat ihre Runden gedreht und erwartet nun Ihre geschätzte Aufmerksamkeit. "
            "Ich würde es ja selbst tun, aber mir fehlen bedauerlicherweise die Hände."
        ),
    ),
    (
        "Du sprichst mit Herrn Max. Fakt: Der Computer läuft und zieht gerade 120 Watt.",
        "Ihr Rechner, Herr Max, verschlingt gerade 120 Watt. Ich vermute, er hat inzwischen ein eigenes Zimmer beantragt.",
    ),
]

FALLBACK = "Verzeihung, ich darf vermelden: {fact}"

_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def numbers(text: str) -> set[str]:
    return {n.replace(",", ".") for n in _NUMBER.findall(text)}


def is_faithful(reply: str, fact: str) -> bool:
    """Every number the butler says must come from the fact."""
    return numbers(reply) <= numbers(fact)


def clean(reply: str) -> str:
    reply = re.sub(r"<think>.*?</think>", "", reply, flags=re.DOTALL)
    reply = re.sub(r"[*_#`]", "", reply)
    return " ".join(reply.split()).strip().strip('"„“')


def build_messages(fact: str, audience: str) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": PERSONA}]
    for question, answer in EXAMPLES:
        messages += [
            {"role": "user", "content": question},
            {"role": "assistant", "content": answer},
        ]
    messages.append(
        {"role": "user", "content": f"Du sprichst mit {audience}. Fakt: {fact}"}
    )
    return messages


class Butler:
    def __init__(
        self,
        session: aiohttp.ClientSession,
        url: str,
        key: str | None,
        timeout_s: float,
        temperature: float,
    ):
        self.session, self.url, self.key = session, url, key
        self.timeout = aiohttp.ClientTimeout(total=timeout_s)
        self.temperature = temperature

    async def _complete(
        self, messages: list[dict[str, str]], temperature: float
    ) -> str:
        body: dict[str, Any] = {
            "messages": messages,
            "temperature": temperature,
            "max_tokens": 160,
            "chat_template_kwargs": {"enable_thinking": False},
        }
        headers = {"Authorization": f"Bearer {self.key}"} if self.key else {}
        async with self.session.post(
            self.url, json=body, headers=headers, timeout=self.timeout
        ) as resp:
            resp.raise_for_status()
            data = await resp.json()
        return clean(data["choices"][0]["message"]["content"])

    async def phrase(self, fact: str, audience: str) -> str:
        messages = build_messages(fact, audience)
        for temperature in (self.temperature, 0.3):
            try:
                reply = await self._complete(messages, temperature)
            except (aiohttp.ClientError, TimeoutError, KeyError, ValueError) as exc:
                log.warning("LLM unavailable: %s", exc)
                break
            if reply and is_faithful(reply, fact):
                return reply
            log.info("Rejected reply with invented numbers: %r", reply)
        return FALLBACK.format(fact=fact)
