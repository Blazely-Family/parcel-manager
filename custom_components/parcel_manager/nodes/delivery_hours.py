"""Node: is it delivery hours now?

In:  the time now, the start and end of delivery hours (the "Deliveries
     from" and "Deliveries until" settings)
Out: True / False

Couriers don't come in the evening or at night, so straight-away nudges
(a gate closing, or a "coming today" email arriving) only go out in these
hours. The morning nudge has its own time and isn't affected, nor are
missed, delivered-while-out and ready-to-collect alerts.
Start == end means all day. An end before the start wraps past midnight.
"""

from __future__ import annotations

from datetime import time


def in_delivery_hours(now: time, start: time, end: time) -> bool:
    if start == end:
        return True
    if start < end:
        return start <= now < end
    return now >= start or now < end
