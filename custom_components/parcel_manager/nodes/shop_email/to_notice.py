"""Node: the AI model's answer -> a Notice, keeping only what can be checked.

In:  the model's answer (a dict, untrusted), the Email, the request's refs,
     today, and the listed parcels (optional)
Out: a Notice, or None when it isn't a delivery update (or the answer is
     unusable)

Checks
- status must be one of the known kinds.
- tracking_number must look like one (8-40 letters and digits) AND appear in
  the email text, so a made-up number is dropped. If the model gave none
  but a listed parcel's number is in the email, that number is used.
- order_number must look like one (6-40 letters, digits and dashes) AND
  appear in the email text; if the model gave none, order_details reads one
  from the email. A quoted item name in the subject is added to contents
  the same way.
- expected_by must be a real date from a week ago to 90 days ahead.
- shop is trimmed to 60 characters.
- same_as must be one of the ids the model was given.
- contents goes through clean_contents (short, plain, and in the email).
- collect_from / collect_by go through collect_details, ready to collect only.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Any

from ..match import same_tracking
from ..notice import AWAITING_COLLECTION, Email, Notice
from .build_request import NONE, STATUSES
from .clean_contents import clean_contents
from .collect_details import collect_by, collect_place
from .order_details import item_in_subject, order_in_email

CARRIER = "Shop email"
_TRACKING = re.compile(r"^[A-Z0-9]{8,40}$")


def _text(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def _tracking(value: Any, email: Email) -> str | None:
    number = re.sub(r"\s", "", _text(value)).upper()
    if not _TRACKING.match(number):
        return None
    squashed = re.sub(r"\s", "", f"{email.subject}\n{email.text}").upper()
    return number if number in squashed else None


_ORDER = re.compile(r"^[A-Z0-9][A-Z0-9-]{5,39}$")


def _order(value: Any, email: Email) -> str | None:
    number = re.sub(r"[\s#]", "", _text(value)).upper()
    if not _ORDER.match(number) or not re.search(r"\d", number):
        return None
    squashed = re.sub(r"\s", "", f"{email.subject}\n{email.text}").upper()
    return number if number in squashed else None


def _listed_tracking(email: Email, listed: dict[str, dict[str, Any]] | None) -> str | None:
    """A listed parcel's tracking number written in the email, if exactly one is.

    Also when the email only has the start of it (match.same_tracking: a
    carrier's shorter consignment number); then the email's number is used.
    """
    squashed = re.sub(r"\s", "", f"{email.subject}\n{email.text}").upper()
    tokens = set(re.findall(r"[A-Z0-9]{10,}", f"{email.subject}\n{email.text}".upper()))
    found = set()
    for p in (listed or {}).values():
        for number in [p.get("tracking"), *(p.get("other_tracking") or [])]:
            if not number or len(number) < 8:
                continue
            if number.upper() in squashed:
                found.add(number)
            else:
                found |= {t for t in tokens if t != number.upper() and same_tracking(t, number)}
    return found.pop() if len(found) == 1 else None


def _with_subject_item(contents: tuple[str, ...], email: Email) -> tuple[str, ...]:
    item = item_in_subject(email)
    if not item or any(item.lower() in c.lower() or c.lower() in item.lower() for c in contents):
        return contents
    return (*contents, item)[:5]


def _by_date(value: Any, today: date) -> date | None:
    try:
        day = date.fromisoformat(_text(value)[:10])
    except ValueError:
        return None
    if today - timedelta(days=7) <= day <= today + timedelta(days=90):
        return day
    return None


def to_notice(
    answer: Any,
    email: Email,
    refs: dict[str, str],
    today: date,
    listed: dict[str, dict[str, Any]] | None = None,
) -> Notice | None:
    if not isinstance(answer, dict) or answer.get("is_delivery_update") is not True:
        return None
    status = _text(answer.get("status"))
    if status not in STATUSES:
        return None
    shop = _text(answer.get("shop"))[:60] or None
    same_as = _text(answer.get("same_as"))
    collecting = status == AWAITING_COLLECTION
    return Notice(
        carrier=CARRIER,
        kind=status,
        sender_name=shop,
        tracking=_tracking(answer.get("tracking_number"), email) or _listed_tracking(email, listed),
        order=_order(answer.get("order_number"), email) or order_in_email(email),
        by_date=_by_date(answer.get("expected_by"), today),
        received=email.received,
        same_as=refs.get(same_as) if same_as != NONE else None,
        contents=_with_subject_item(clean_contents(answer.get("contents"), email), email),
        collect_place=collect_place(answer.get("collect_from"), email) if collecting else None,
        collect_by=collect_by(answer.get("collect_by"), today) if collecting else None,
    )
