"""Node: the AI model's pick-up place and collect-by date -> checked values.

In:  the model's answer values for collect_from and collect_by (untrusted),
     the Email, today
Out: collect_place() -> the place as written in the email, or None
     collect_by() -> a date, or None

Checks
- Every comma-separated part of the place must appear in the email
  (ignoring case and spacing), so a made-up post office is dropped but a
  name and an address on separate lines, joined with a comma, is kept.
  Kept to 80 characters.
- The collect-by date must be a real date from today to 60 days ahead.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from ..notice import Email

MAX_PLACE_CHARS = 80


def _squash(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def collect_place(value: Any, email: Email) -> str | None:
    place = re.sub(r"\s+", " ", str(value or "")).strip(" .,;:")
    if len(place) < 3:
        return None
    text = _squash(f"{email.subject}\n{email.text}")
    parts = [_squash(part) for part in place.split(",") if part.strip()]
    if not parts or any(part not in text for part in parts):
        return None
    return place[:MAX_PLACE_CHARS]


def collect_by(value: Any, today: date) -> date | None:
    try:
        day = date.fromisoformat(str(value or "").strip()[:10])
    except ValueError:
        return None
    return day if today <= day <= today + timedelta(days=60) else None
