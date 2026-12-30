"""Node: the morning pick-up reminder, in fresh words each day.

In:  the parcels still waiting (already masked when a surprise, see
     surprise.mask), names that must never be said (shops of surprise
     parcels), today
Out: build_request() -> (instructions, structure) for an AI Task
     check_line() -> the model's line if it is safe to use, else None
     plain_line() -> the fixed fallback line, e.g. "There's still a parcel
     waiting to be picked up from Example Post Shop."

Each day gets a different tone (TONES), so the words change. The model only rewords: the facts come from here, and check_line() makes
sure they survive. A line is used only if it:
- is one or two short sentences (at most 220 characters, no links),
- names every pick-up place given (when one parcel is waiting) or the
  number of parcels (when more are),
- says the collect-by day when there is one,
- never says a hidden name.
Anything else, or no answer, uses plain_line().
"""

from __future__ import annotations

import re
from datetime import date
from typing import Any

from .collection import by_words

MAX_CHARS = 220
# A different flavour each day, so the words change even for the same parcel.
TONES = ("cheerful", "gently teasing", "matter-of-fact and brief", "playful", "warm and encouraging")
_NUMBERS = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}


def _facts(waiting: list[dict[str, Any]], today: date) -> list[str]:
    if len(waiting) != 1:
        return [f"{len(waiting)} parcels are still waiting to be picked up."]
    p = waiting[0]
    who = p.get("sender_name")
    facts = [f"One parcel{' from ' + who if who else ''} is still waiting to be picked up."]
    if p.get("collect_place"):
        facts.append(f"Pick it up from: {p['collect_place']}")
    by = by_words(p.get("collect_by"), today)
    if by:
        facts.append(f"Last day: {by}")
    return facts


def plain_line(waiting: list[dict[str, Any]], today: date) -> str:
    if len(waiting) != 1:
        return f"There are still {len(waiting)} parcels waiting to be picked up."
    p = waiting[0]
    who = p.get("sender_name")
    text = f"There's still a parcel{' from ' + who if who else ''} waiting to be picked up"
    if p.get("collect_place"):
        text += f" from {p['collect_place']}"
    by = by_words(p.get("collect_by"), today)
    if by:
        text += f", {by}"
    return text + "."


def build_request(waiting: list[dict[str, Any]], today: date) -> tuple[str, dict[str, Any]]:
    facts = "\n".join(f"- {f}" for f in _facts(waiting, today))
    instructions = f"""Write one short, friendly morning reminder for a family that a parcel is still waiting to be picked up. It is read out loud in the house and sent to their phones.

Facts (use all of them, word for word for any place, day or number; add no others):
{facts}

Rules:
- Today's tone: {TONES[today.toordinal() % len(TONES)]}. One or two short sentences, natural Australian English.
- Make it clear it's a reminder, not new news (it's still waiting).
- Word it differently from a plain announcement; don't start with "Reminder".
- No questions, no emoji, no lists."""
    structure = {
        "line": {
            "description": "The reminder, one or two short sentences",
            "required": True,
            "selector": {"text": {}},
        }
    }
    return instructions, structure


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def check_line(
    answer: Any, waiting: list[dict[str, Any]], hidden: list[str], today: date
) -> str | None:
    if not isinstance(answer, dict):
        return None
    line = re.sub(r"\s+", " ", str(answer.get("line") or "")).strip()
    said = _squash(line)
    if not line or len(line) > MAX_CHARS or "http" in said or "www." in said:
        return None
    if any(name and _squash(name) in said for name in hidden):
        return None
    if len(waiting) != 1:
        n = len(waiting)
        if str(n) not in said and _NUMBERS.get(n, "\0") not in said:
            return None
        return line
    p = waiting[0]
    if p.get("collect_place") and _squash(p["collect_place"]) not in said:
        return None
    by = by_words(p.get("collect_by"), today)
    if by and _squash(by.removeprefix("by ")) not in said:
        return None
    return line
