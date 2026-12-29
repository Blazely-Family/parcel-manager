"""Wiring: one ParcelManager per config entry.

In:  imap_content events, the clock, phone button taps, the gate's state
Out: the parcel list and last notice (read by the entities), nudges to
     phones and panels, and opening the gate when someone taps

This file only connects things: it gathers inputs through the adapters, runs
them through the nodes, and hands results to the entities and adapters. The
rules live in nodes/.

    imap_content -> adapters/imap -> Email
        every email -> email_verdict -> Last email sensor + one log line
        Email + Configure's people -> recipient.recipient -> Notice.recipient (who it's for)
        Notice -> duplicate.check (second copies, late notices) -> stop
        Email -> carriers.read_notice ----------------------------> Notice
        Email -> (no carrier) shop_email nodes + adapters/ai_task -> Notice
        Notice -> ledger.apply_notice -> parcels
        Notice -> nudge.nudge_for_notice -> nudge
        Notice -> collection.collection_alert_due -> surprise.mask -> collection.collection_message -> adapters/notify (no button)
        Notice + adapters/presence -> missed_alert -> adapters/notify (phones; panels only if someone's home)
        Notice + adapters/presence -> delivered_away -> adapters/notify (phones only)

    clock (every 30 s) -> ledger.age_out -> parcels
    clock -> nudge.morning_check_due -> ready.ready_today -> nudge.nudge_for_morning -> nudge
    clock -> nudge.morning_check_due -> collection.reminder_due -> reminder_words (AI Task, checked; plain if not) -> adapters/notify (no button)
    voice "picked it up" -> collected.mark_collected
    gate closes -> nudge.gate_close_parcels -> nudge (those parcels)
    gate-close and same-day nudges only when delivery_hours.in_delivery_hours

    nudge: expected.expected_parcels -> ready.ready_today -> surprise.mask -> message.nudge_message -> adapters/notify
    voice "X is a surprise (for Sam)" -> surprise.mark; "X is for Sam" -> recipient_mark.mark_for
    new parcels -> surprise.apply_marks (all waiting marks, nodes/marks.py)
    shown anywhere (sensors, action) -> surprise.mask / surprise.mask_notice

    phone tap -> open_action.opens_gate -+
    Open gate button --------------------+-> adapters/gate.open_gate
"""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from typing import Any, Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import (
    async_track_state_change_event,
    async_track_time_interval,
)
from homeassistant.util import dt as dt_util

from .adapters import ai_task, gate, imap, notify, presence
from .adapters.storage import ParcelStore
from .const import (
    CONF_GATE,
    CONF_IMAP_ENTRY,
    CONF_PANEL_SCRIPT,
    CONF_PEOPLE,
    CONF_PHONES,
    CONF_SHOP_READER,
    DOMAIN,
    GATE_CLOSE_COOLDOWN_MINUTES,
    OPEN_ACTION_TITLE,
    TICK_SECONDS,
)
from .nodes.carriers import read_notice
from .nodes.collection import TITLE as TITLE_COLLECT
from .nodes.collection import (
    collection_alert_due,
    collection_message,
    missed_parcels,
    reminder_due,
    waiting_parcels,
)
from .nodes.collected import mark_collected
from .nodes import reminder_words
from .nodes import duplicate
from .nodes import email_verdict as ev
from .nodes.delivery_hours import in_delivery_hours
from .nodes.delivered_away import delivered_away_due, delivered_message
from .nodes.missed_alert import missed_alert_due, missed_message
from .nodes.expected import expected_parcels
from .nodes.ledger import age_out, apply_notice
from .nodes.match import find_parcel, same_name
from .nodes import surprise
from .nodes.recipient import parse_people, recipient
from .nodes.recipient_mark import mark_for
from .nodes.message import nudge_message
from .nodes.nudge import (
    gate_close_parcels,
    morning_check_due,
    nudge_for_morning,
    nudge_for_notice,
)
from .nodes.notice import Email, Notice
from .nodes.open_action import action_id, opens_gate
from .nodes.ready import ready_today
from .nodes.shop_email.build_request import build_request
from .nodes.shop_email.looks_like_delivery import looks_like_delivery
from .nodes.shop_email.to_notice import to_notice

_LOGGER = logging.getLogger(__name__)

EVENT_PHONE_ACTION = "mobile_app_notification_action"


def signal_update(entry_id: str) -> str:
    """Dispatcher signal the entities listen on."""
    return f"{DOMAIN}_{entry_id}_update"


def parse_time(text: str) -> time:
    parts = [int(p) for p in str(text).split(":")]
    while len(parts) < 3:
        parts.append(0)
    return time(parts[0], parts[1], parts[2])


class ParcelManager:
    """Keeps the parcel list and nudges when the gate should be opened."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry_id = entry.entry_id
        self.cfg: dict[str, Any] = {**entry.data, **entry.options}
        self._store = ParcelStore(hass, entry.entry_id)
        self.state: dict[str, Any] = {}
        self._unsubs: list[Callable[[], None]] = []

    # ---- read by the entities ---------------------------------------------

    @property
    def parcels(self) -> dict[str, dict[str, Any]]:
        return self.state["parcels"]

    @property
    def expected(self) -> list[dict[str, Any]]:
        return expected_parcels(self.parcels)

    def ready(self, today: date) -> list[dict[str, Any]]:
        """Expected parcels worth a nudge today (see nodes/ready.py)."""
        return ready_today(
            self.expected, today, int(self.settings["on_the_way_wait_days"])
        )

    @property
    def shown(self) -> list[dict[str, Any]]:
        """Expected parcels as safe to show anywhere: surprises masked."""
        return [surprise.mask(p) for p in self.expected]

    @property
    def waiting(self) -> list[dict[str, Any]]:
        """Parcels waiting to be collected, as safe to show (surprises masked)."""
        return [surprise.mask(p) for p in waiting_parcels(self.parcels)]

    @property
    def missed(self) -> list[dict[str, Any]]:
        """Missed deliveries not ready to pick up yet (surprises masked)."""
        return [surprise.mask(p) for p in missed_parcels(self.parcels)]

    @property
    def surprise_count(self) -> int:
        """Surprise parcels listed + marks still waiting (never their names)."""
        listed = sum(1 for p in self.parcels.values() if p.get("surprise"))
        return listed + sum(
            1 for m in self.state["surprise_marks"] if surprise.is_surprise_mark(m)
        )

    @property
    def last_notice(self) -> dict[str, Any] | None:
        return self.state["last_notice"]

    @property
    def last_email(self) -> dict[str, Any] | None:
        return self.state.get("last_email")

    @property
    def settings(self) -> dict[str, Any]:
        return self.state["settings"]

    @property
    def gate_entity(self) -> str:
        return self.cfg[CONF_GATE]

    # ---- lifecycle -------------------------------------------------------

    async def async_load(self) -> None:
        self.state = await self._store.load()

    @callback
    def start(self) -> None:
        bus = self.hass.bus
        self._unsubs.append(bus.async_listen(imap.EVENT_IMAP_CONTENT, self._on_imap))
        self._unsubs.append(bus.async_listen(EVENT_PHONE_ACTION, self._on_phone_action))
        self._unsubs.append(
            async_track_state_change_event(
                self.hass, [self.gate_entity], self._on_gate_change
            )
        )
        self._unsubs.append(
            async_track_time_interval(
                self.hass, self._on_tick, timedelta(seconds=TICK_SECONDS)
            )
        )
        self.hass.async_create_task(self._run_clock(dt_util.now()))

    @callback
    def stop(self) -> None:
        while self._unsubs:
            self._unsubs.pop()()

    # ---- settings written by the entities -----------------------------------

    def set_setting(self, key: str, value: Any) -> None:
        self.settings[key] = value
        self._changed()

    def clear_parcels(self) -> None:
        self.state["parcels"] = {}
        self._changed()

    def mark_surprise(
        self,
        shop: str,
        tracking_end: str | None,
        item: str | None = None,
        for_person: str | None = None,
    ) -> tuple[str, int]:
        """Voice: "the parcel from X (with Y in it) is a surprise (for Sam)". Returns (result, how many fit)."""
        parcels, marks, result, fits = surprise.mark(
            self.parcels, self.state["surprise_marks"], shop, tracking_end,
            dt_util.now().date(), item, for_person,
        )
        self.state["parcels"], self.state["surprise_marks"] = parcels, marks
        if result == surprise.MARKED and self.state["last_notice"]:
            last = self.state["last_notice"]
            if any(p.get("surprise") and (
                (last.get("tracking") and p.get("tracking") == last.get("tracking"))
                or same_name(p.get("sender_name"), last.get("sender_name"))
            ) for p in parcels.values()):
                self.state["last_notice"] = surprise.mask_notice(last)
        self._changed()
        return result, fits

    def mark_for(
        self,
        shop: str | None,
        tracking_end: str | None,
        item: str | None,
        person: str,
    ) -> tuple[str, int]:
        """Voice: "the parcel from X is for Sam". Returns (result, how many fit)."""
        parcels, marks, result, fits = mark_for(
            self.parcels, self.state["surprise_marks"], shop, tracking_end,
            item, person, dt_util.now().date(),
        )
        self.state["parcels"], self.state["surprise_marks"] = parcels, marks
        self._changed()
        return result, fits

    def mark_collected(self, shop: str | None, tracking_end: str | None) -> tuple[str, int]:
        """Voice: "I've picked up the parcel from X". Returns (result, how many fit)."""
        parcels, result, fits = mark_collected(self.parcels, shop, tracking_end)
        self.state["parcels"] = parcels
        self._changed()
        return result, fits

    def clear_surprises(self) -> None:
        """Device page only: forget every surprise mark (not offered by voice).

        Who a parcel is for stays.
        """
        self.state["surprise_marks"] = surprise.without_surprises(
            self.state["surprise_marks"]
        )
        self.state["parcels"] = {
            k: {**p, "surprise": False} for k, p in self.parcels.items()
        }
        if self.state["last_notice"]:
            self.state["last_notice"].pop("surprise", None)
        self._changed()

    async def open_gate(self) -> None:
        await gate.open_gate(self.hass, self.gate_entity)

    # ---- inputs ----------------------------------------------------------

    @callback
    def _on_imap(self, event: Event) -> None:
        if imap.is_from_entry(event.data, self.cfg[CONF_IMAP_ENTRY]):
            self.hass.async_create_task(self._read_email(dict(event.data)))

    @callback
    def _on_tick(self, now: datetime) -> None:
        self.hass.async_create_task(self._run_clock(now))

    @callback
    def _on_gate_change(self, event: Event) -> None:
        old, new = event.data.get("old_state"), event.data.get("new_state")
        self.hass.async_create_task(
            self._gate_changed(old.state if old else None, new.state if new else None)
        )

    @callback
    def _on_phone_action(self, event: Event) -> None:
        today = dt_util.now().date()
        if opens_gate(event.data.get("action"), today):
            _LOGGER.info("Opening %s for a delivery (phone)", self.gate_entity)
            self.hass.async_create_task(self.open_gate())

    # ---- one email -------------------------------------------------------

    async def _read_email(self, data: dict[str, Any]) -> None:
        seen_id = imap.seen_id(data)
        if seen_id and seen_id in self.state["seen_uids"]:
            return
        email = await imap.email_from_event(self.hass, data, self.cfg[CONF_IMAP_ENTRY])
        if seen_id:
            self.state["seen_uids"].append(seen_id)
        notice = read_notice(email)
        reason = ev.CARRIER_NOTICE
        if notice is None:
            notice, reason = await self._read_shop_email(email)
        if notice is None:
            self._record_verdict(ev.verdict(reason, email))
            return
        notice = replace(
            notice, recipient=recipient(email, parse_people(self.cfg.get(CONF_PEOPLE)))
        )

        today = dt_util.now().date()
        repeat = duplicate.check(
            notice, today, self.state["recent_notices"], self.state["delivered_tracking"]
        )
        if repeat is not None:
            self._record_verdict(ev.verdict(repeat, email))
            return
        self.state["recent_notices"], self.state["delivered_tracking"] = duplicate.remember(
            notice, today, self.state["recent_notices"], self.state["delivered_tracking"]
        )
        before = find_parcel(self.parcels, notice)
        was_surprise = before is not None and self.parcels[before].get("surprise")
        listed_before = surprise.mask(self.parcels[before]) if before is not None else None
        parcels, marks = surprise.apply_marks(
            apply_notice(self.parcels, notice, today),
            self.state["surprise_marks"],
            today,
        )
        self.state["parcels"], self.state["surprise_marks"] = parcels, marks
        after = find_parcel(parcels, notice)
        is_surprise = was_surprise or (
            after is not None and parcels[after].get("surprise")
        )
        self.state["last_notice"] = {
            "carrier": notice.carrier,
            "kind": notice.kind,
            "sender_name": notice.sender_name,
            "tracking": notice.tracking,
            "by_date": notice.by_date.isoformat() if notice.by_date else None,
            "subject": email.subject,
            "at": dt_util.now().isoformat(),
        }
        if is_surprise:
            self.state["last_notice"] = surprise.mask_notice(self.state["last_notice"])
        self._record_verdict(ev.verdict(reason, email, notice, bool(is_surprise)))

        if nudge_for_notice(
            enabled=bool(self.settings["nudges_on"]) and self._delivery_hours(),
            gate_closed=gate.is_closed(self.hass, self.gate_entity),
            checked_today=self.state["checked_on"] == today.isoformat(),
            notice=notice,
            today=today,
        ):
            await self._nudge(today)

        if collection_alert_due(bool(self.settings["nudges_on"]), notice, today):
            parcel = surprise.mask(parcels[after]) if after is not None else None
            await self._collection_alert(today, parcel)

        on = bool(self.settings["nudges_on"])
        if missed_alert_due(on, notice, today):
            home = presence.anyone_home(self.hass)
            parcel = surprise.mask(parcels[after]) if after is not None else None
            title, message = missed_message(parcel, home)
            await self._tell(title, message, panels=home is not False)

        if delivered_away_due(
            on, notice, today, presence.anyone_home(self.hass),
            status_before=(listed_before or {}).get("status"),
        ):
            # Not listed but a surprise mark is waiting: it might be that one.
            hide = is_surprise or (
                before is None
                and any(surprise.is_surprise_mark(m) for m in self.state["surprise_marks"])
            )
            title, message = delivered_message(listed_before, notice, hide)
            await self._tell(title, message, panels=False)

    async def _read_shop_email(self, email: Email) -> tuple[Notice | None, str]:
        """No carrier rule matched: let the AI Task read it, if one is picked.

        Returns the Notice (or None) and the reason code (see email_verdict).
        """
        reader = self.cfg.get(CONF_SHOP_READER)
        if not reader:
            return None, ev.NO_SHOP_READER
        if not looks_like_delivery(email):
            return None, ev.NO_DELIVERY_WORDS
        today = dt_util.now().date()
        request = build_request(email, self.parcels, today)
        answer = await ai_task.generate(self.hass, reader, request)
        notice = to_notice(answer, email, request.refs, today, self.parcels)
        if notice is None:
            return None, ev.shop_reason(answer)
        return notice, ev.SHOP_NOTICE

    def _record_verdict(self, verdict: dict[str, Any]) -> None:
        """Keep it for the Last email sensor and log one line (no subject)."""
        self.state["last_email"] = {**verdict, "at": dt_util.now().isoformat()}
        _LOGGER.info(
            "Email from %s: %s (%s)",
            verdict["from"] or "a hidden sender",
            verdict["result"],
            verdict["detail"],
        )
        self._changed()

    # ---- the clock -------------------------------------------------------

    async def _run_clock(self, now: datetime) -> None:
        now = dt_util.as_local(now)
        today = now.date()
        aged = age_out(self.parcels, today, int(self.settings["forget_after_days"]))
        aged, marks = surprise.apply_marks(aged, self.state["surprise_marks"], today)
        if aged != self.parcels or marks != self.state["surprise_marks"]:
            self.state["parcels"], self.state["surprise_marks"] = aged, marks
            self._changed()

        checked_today = self.state["checked_on"] == today.isoformat()
        if not morning_check_due(
            now.time(), parse_time(self.settings["nudge_time"]), checked_today
        ):
            return
        self.state["checked_on"] = today.isoformat()
        self._changed()
        if nudge_for_morning(
            enabled=bool(self.settings["nudges_on"]),
            gate_closed=gate.is_closed(self.hass, self.gate_entity),
            ready=self.ready(today),
        ):
            await self._nudge(today)
        if reminder_due(
            bool(self.settings["nudges_on"]), self.waiting, self.state.get("collect_alerted_on"), today
        ):
            await self._collection_alert(today, None, reminder=True)

    # ---- the gate ----------------------------------------------------------

    async def _gate_changed(self, old: str | None, new: str | None) -> None:
        now = dt_util.now()
        last = self.state.get("gate_close_nudged_at")
        minutes = (
            (now - datetime.fromisoformat(last)).total_seconds() / 60 if last else None
        )
        parcels = gate_close_parcels(
            enabled=bool(self.settings["nudges_on"]) and self._delivery_hours(),
            old_state=old,
            new_state=new,
            expected=self.expected,
            minutes_since_last=minutes,
            cooldown_minutes=GATE_CLOSE_COOLDOWN_MINUTES,
        )
        if not parcels:
            return
        self.state["gate_close_nudged_at"] = now.isoformat()
        self._changed()
        await self._nudge(now.date(), parcels)

    def _delivery_hours(self) -> bool:
        """Is it delivery hours now? (straight-away nudges only)"""
        return in_delivery_hours(
            dt_util.now().time(),
            parse_time(self.settings["delivery_start"]),
            parse_time(self.settings["delivery_end"]),
        )

    # ---- outputs ---------------------------------------------------------

    async def _nudge(
        self, today: date, parcels: list[dict[str, Any]] | None = None
    ) -> None:
        expected = parcels if parcels is not None else self.ready(today)
        if not expected:
            return
        title, message = nudge_message(
            [surprise.mask(p) for p in expected],
            gate.name(self.hass, self.gate_entity),
        )
        await notify.send_to_phones(
            self.hass,
            list(self.cfg.get(CONF_PHONES) or []),
            title,
            message,
            action_id(today),
            OPEN_ACTION_TITLE,
        )
        await notify.announce_on_panels(
            self.hass, self.cfg.get(CONF_PANEL_SCRIPT), message
        )

    async def _collection_alert(
        self, today: date, parcel: dict[str, Any] | None, reminder: bool = False
    ) -> None:
        """Ready to collect: phones + panels, any gate state, no Open button.

        reminder=True is the morning reminder about everything still waiting.
        """
        if reminder:
            title, message = TITLE_COLLECT, await self._reminder_line(today)
        else:
            title, message = collection_message(parcel, today)
            self.state["collect_alerted_on"] = today.isoformat()
            self._changed()
        await notify.send_to_phones(
            self.hass,
            list(self.cfg.get(CONF_PHONES) or []),
            title,
            message,
            None,
            OPEN_ACTION_TITLE,
            tag=notify.TAG_COLLECT,
        )
        await notify.announce_on_panels(
            self.hass, self.cfg.get(CONF_PANEL_SCRIPT), message
        )

    async def _reminder_line(self, today: date) -> str:
        """Fresh words from the AI Task when one is picked; checked, else plain."""
        waiting = self.waiting
        reader = self.cfg.get(CONF_SHOP_READER)
        if reader:
            hidden = [
                p.get("sender_name") or ""
                for p in self.parcels.values()
                if p.get("surprise")
            ]
            instructions, structure = reminder_words.build_request(waiting, today)
            answer = await ai_task.generate_data(
                self.hass, reader, "Parcel Manager: word a pick-up reminder",
                instructions, structure, timeout=60,
            )
            line = reminder_words.check_line(answer, waiting, hidden, today)
            if line:
                return line
        return reminder_words.plain_line(waiting, today)

    async def _tell(self, title: str, message: str, panels: bool) -> None:
        """A news alert (missed, delivered while out): no button, own tag."""
        await notify.send_to_phones(
            self.hass,
            list(self.cfg.get(CONF_PHONES) or []),
            title,
            message,
            None,
            OPEN_ACTION_TITLE,
            tag=notify.TAG_NEWS,
        )
        if panels:
            await notify.announce_on_panels(
                self.hass, self.cfg.get(CONF_PANEL_SCRIPT), message
            )

    def _changed(self) -> None:
        self._store.save(self.state)
        async_dispatcher_send(self.hass, signal_update(self.entry_id))
