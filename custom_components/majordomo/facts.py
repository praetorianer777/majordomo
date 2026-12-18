"""Single-fact sentences from the house state; the LLM only ever sees one of them."""

from __future__ import annotations

import random
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

State = Mapping[str, Any]
States = Mapping[str, State]

WEATHER_DE = {
    "clear-night": "klar",
    "cloudy": "bewölkt",
    "fog": "neblig",
    "hail": "Hagel",
    "lightning": "Gewitter",
    "lightning-rainy": "Gewitter mit Regen",
    "partlycloudy": "teilweise bewölkt",
    "pouring": "Starkregen",
    "rainy": "Regen",
    "snowy": "Schnee",
    "snowy-rainy": "Schneeregen",
    "sunny": "sonnig",
    "windy": "windig",
    "windy-variant": "windig und bewölkt",
}


def _value(states: States, entity: str | None) -> float | None:
    if not entity or entity not in states:
        return None
    try:
        return float(states[entity]["state"])
    except (TypeError, ValueError, KeyError):
        return None


def fmt(value: float) -> str:
    return (
        str(round(value))
        if abs(value) >= 10
        else f"{value:.1f}".rstrip("0").rstrip(".")
    )


def weather(states: States, facts: Mapping[str, str], now: datetime) -> str | None:
    entity = facts.get("weather")
    if not entity or entity not in states:
        return None
    s = states[entity]
    temp = s.get("attributes", {}).get("temperature")
    text = WEATHER_DE.get(s.get("state", ""), None)
    if text is None or temp is None:
        return None
    return f"Draußen ist es {text} bei {fmt(float(temp))} Grad."


def solar(states: States, facts: Mapping[str, str], now: datetime) -> str | None:
    pv = _value(states, facts.get("pv_power"))
    home = _value(states, facts.get("home_power"))
    if pv is None or home is None or not 8 <= now.hour <= 17:
        return None
    if pv > home:
        return f"Die Solaranlage liefert gerade {fmt(pv)} Watt, mehr als das Haus mit {fmt(home)} Watt verbraucht."
    return f"Die Solaranlage liefert gerade nur {fmt(pv)} Watt, das Haus verbraucht {fmt(home)} Watt."


def grid_price(states: States, facts: Mapping[str, str], now: datetime) -> str | None:
    price = _value(states, facts.get("grid_price"))
    if price is None:
        return None
    return f"Strom aus dem Netz kostet gerade {round(price * 100)} Cent pro Kilowattstunde."


def pc(states: States, facts: Mapping[str, str], now: datetime) -> str | None:
    watts = _value(states, facts.get("pc_power"))
    if watts is None or watts < 50:
        return None
    return f"Der Computer läuft und zieht gerade {fmt(watts)} Watt."


def time_of_day(states: States, facts: Mapping[str, str], now: datetime) -> str | None:
    return f"Es ist {now.hour} Uhr {now.minute:02d}, ein {('Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag', 'Sonntag')[now.weekday()]}."


PROVIDERS: list[Callable[[States, Mapping[str, str], datetime], str | None]] = [
    weather,
    solar,
    grid_price,
    pc,
    time_of_day,
]


def random_fact(
    states: States, facts: Mapping[str, str], now: datetime, rng: random.Random
) -> str:
    candidates = [f for f in (p(states, facts, now) for p in PROVIDERS) if f]
    return rng.choice(candidates)
