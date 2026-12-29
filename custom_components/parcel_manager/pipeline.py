"""Wiring: one ParcelManager per config entry.

In:  imap_content events, the clock, phone button taps, the gate's state
Out: the parcel list and last notice (read by the entities), nudges to
     phones and panels, and opening the gate when someone taps

This file only connects things: it gathers inputs through the adapters, runs
them through the nodes, and hands results to the entities and adapters. The
rules live in nodes/.

    imap_content -> adapters/imap -> Email
        Email -> carriers.read_notice ----------------------------> Notice
        Email -> (no carrier) shop_email nodes + adapters/ai_task -> Notice
        Notice -> ledger.apply_notice -> parcels
        Notice -> nudge.nudge_for_notice -> nudge

    clock (every 30 s) -> ledger.age_out -> parcels
    clock -> nudge.morning_check_due -> ready.ready_today -> nudge.nudge_for_morning -> nudge
    gate closes -> nudge.gate_close_parcels -> nudge (those parcels)

    nudge: expected.expected_parcels -> ready.ready_today -> message.nudge_message -> adapters/notify

    phone tap -> open_action.opens_gate -+
    Open gate button --------------------+-> adapters/gate.open_gate
"""

from __future__ import annotations

import logging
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

from .adapters import ai_task, gate, imap, notify
from .adapters.storage import ParcelStore
from .const import (
    CONF_GATE,
    CONF_IMAP_ENTRY,
    CONF_PANEL_SCRIPT,
    CONF_PHONES,
    CONF_SHOP_READER,
    DOMAIN,
    GATE_CLOSE_COOLDOWN_MINUTES,
    OPEN_ACTION_TITLE,
    TICK_SECONDS,
)
from .nodes.carriers import read_notice
from .nodes.expected import expected_parcels
from .nodes.ledger import age_out, apply_notice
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
    def last_notice(self) -> dict[str, Any] | None:
        return self.state["last_notice"]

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
        uid = str(data.get("uid") or "")
        if uid and uid in self.state["seen_uids"]:
            return
        email = await imap.email_from_event(self.hass, data, self.cfg[CONF_IMAP_ENTRY])
        if uid:
            self.state["seen_uids"].append(uid)
        notice = read_notice(email) or await self._read_shop_email(email)
        if notice is None:
            self._changed()
            return

        today = dt_util.now().date()
        self.state["parcels"] = apply_notice(self.parcels, notice, today)
        self.state["last_notice"] = {
            "carrier": notice.carrier,
            "kind": notice.kind,
            "sender_name": notice.sender_name,
            "tracking": notice.tracking,
            "by_date": notice.by_date.isoformat() if notice.by_date else None,
            "subject": email.subject,
            "at": dt_util.now().isoformat(),
        }
        self._changed()

        if nudge_for_notice(
            enabled=bool(self.settings["nudges_on"]),
            gate_closed=gate.is_closed(self.hass, self.gate_entity),
            checked_today=self.state["checked_on"] == today.isoformat(),
            notice=notice,
            today=today,
        ):
            await self._nudge(today)

    async def _read_shop_email(self, email: Email) -> Notice | None:
        """No carrier rule matched: let the AI Task read it, if one is picked."""
        reader = self.cfg.get(CONF_SHOP_READER)
        if not reader or not looks_like_delivery(email):
            return None
        today = dt_util.now().date()
        request = build_request(email, self.parcels, today)
        answer = await ai_task.generate(self.hass, reader, request)
        return to_notice(answer, email, request.refs, today)

    # ---- the clock -------------------------------------------------------

    async def _run_clock(self, now: datetime) -> None:
        now = dt_util.as_local(now)
        today = now.date()
        aged = age_out(self.parcels, today, int(self.settings["forget_after_days"]))
        if aged != self.parcels:
            self.state["parcels"] = aged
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

    # ---- the gate ----------------------------------------------------------

    async def _gate_changed(self, old: str | None, new: str | None) -> None:
        now = dt_util.now()
        last = self.state.get("gate_close_nudged_at")
        minutes = (
            (now - datetime.fromisoformat(last)).total_seconds() / 60 if last else None
        )
        parcels = gate_close_parcels(
            enabled=bool(self.settings["nudges_on"]),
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

    # ---- outputs ---------------------------------------------------------

    async def _nudge(
        self, today: date, parcels: list[dict[str, Any]] | None = None
    ) -> None:
        expected = parcels if parcels is not None else self.ready(today)
        if not expected:
            return
        title, message = nudge_message(
            expected, gate.name(self.hass, self.gate_entity)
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

    def _changed(self) -> None:
        self._store.save(self.state)
        async_dispatcher_send(self.hass, signal_update(self.entry_id))
