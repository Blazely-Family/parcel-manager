"""End-to-end tests inside a real (test) Home Assistant.

Fakes: the IMAP entry (only its id and the imap.fetch action), one
Companion app notify action, a panel script, and the gate's state. All names
are made up.
"""

from datetime import datetime
from unittest.mock import patch

from freezegun.api import FrozenDateTimeFactory
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
    async_mock_service,
)

from custom_components.parcel_manager.const import DOMAIN

IMAP_ID = "imap-entry-1"
GATE = "cover.test_gate"
SENDER = "Australia Post <noreply@notifications.auspost.com.au>"
BODIES = {
    "1": "Tracking number: 33TEST0000001\nExpected delivery: By Friday 08 Jan 2027",
    "2": "Your parcel 33TEST0000001 is coming today.",
    "3": "Delivered.",
}


async def _setup(hass: HomeAssistant, freezer: FrozenDateTimeFactory, at: str):
    await hass.config.async_set_time_zone("Australia/Hobart")
    freezer.move_to(dt_util.parse_datetime(at))
    hass.states.async_set(GATE, "closed", {"friendly_name": "Test Gate"})

    async def fetch(call: ServiceCall):
        return {"text": BODIES[call.data["uid"]]}

    hass.services.async_register("imap", "fetch", fetch, supports_response=SupportsResponse.ONLY)
    phone = async_mock_service(hass, "notify", "mobile_app_test_phone")
    panels = async_mock_service(hass, "script", "turn_on")
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            "imap_entry": IMAP_ID,
            "gate": GATE,
            "phones": ["mobile_app_test_phone"],
            "panel_script": "script.test_announce",
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return phone, panels


def _email(hass, uid, subject, entry=IMAP_ID):
    hass.bus.async_fire(
        "imap_content",
        {"entry_id": entry, "uid": uid, "sender": SENDER, "subject": subject,
         "date": dt_util.now(), "initial": False},
    )


async def test_on_its_way_then_morning_nudge(hass, freezer):
    phone, panels = await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    _email(hass, "1", "Your parcel from Example Shop is on its way")
    await hass.async_block_till_done()

    state = hass.states.get("sensor.parcel_manager_expected_parcels")
    assert state.state == "1"
    assert state.attributes["parcels"][0]["by_date"] == "2027-01-08"
    assert phone == []  # before the morning nudge time

    # "On its way" waits 2 days (default) before the morning nudge counts it.
    for day in ("04", "05"):
        freezer.move_to(dt_util.parse_datetime(f"2027-01-{day}T08:15:10+11:00"))
        async_fire_time_changed(hass)
        await hass.async_block_till_done()
        assert phone == []

    freezer.move_to(dt_util.parse_datetime("2027-01-06T08:15:10+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(phone) == 1
    assert phone[0].data["message"] == (
        "A parcel from Example Shop is on its way. Test Gate is closed."
    )
    assert phone[0].data["data"]["actions"][0]["action"] == "PARCEL_MANAGER_OPEN_GATE_20270106"
    assert panels[0].data["variables"]["message"] == phone[0].data["message"]

    # Only once a day.
    freezer.move_to(dt_util.parse_datetime("2027-01-06T09:00:00+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(phone) == 1


async def test_coming_today_after_morning_nudges_now(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T10:00:00+11:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert phone == []  # nothing expected at the morning check
    _email(hass, "2", "Your delivery is coming today")
    await hass.async_block_till_done()
    assert len(phone) == 1
    assert "coming today" in phone[0].data["message"]


async def test_no_nudge_when_gate_open_and_delivered_clears(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    hass.states.async_set(GATE, "open")
    _email(hass, "1", "Your parcel from Example Shop is on its way")
    await hass.async_block_till_done()
    freezer.move_to(dt_util.parse_datetime("2027-01-04T08:16:00+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert phone == []
    _email(hass, "3", "Your parcel from Example Shop has been delivered")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.parcel_manager_expected_parcels").state == "0"
    assert hass.states.get("sensor.parcel_manager_last_notice").state == "delivered"


async def test_other_mailbox_and_repeat_uid_ignored(hass, freezer):
    await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    _email(hass, "1", "Your parcel from Example Shop is on its way", entry="other")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.parcel_manager_expected_parcels").state == "0"


async def test_todays_button_opens_gate_old_one_does_not(hass, freezer):
    await _setup(hass, freezer, "2027-01-04T09:00:00+11:00")
    opened = async_mock_service(hass, "cover", "open_cover")
    hass.bus.async_fire("mobile_app_notification_action", {"action": "PARCEL_MANAGER_OPEN_GATE_20270103"})
    await hass.async_block_till_done()
    assert opened == []
    hass.bus.async_fire("mobile_app_notification_action", {"action": "PARCEL_MANAGER_OPEN_GATE_20270104"})
    await hass.async_block_till_done()
    assert opened[0].data["entity_id"] == GATE


async def test_expected_action_for_voice(hass, freezer):
    await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    _email(hass, "1", "Your parcel from Example Shop is on its way")
    await hass.async_block_till_done()
    result = await hass.services.async_call(
        DOMAIN, "expected", {}, blocking=True, return_response=True
    )
    assert result["count"] == 1
    assert result["summary"] == (
        "Nothing is marked as coming today. On its way: a parcel from Example Shop,"
        " due by Friday 8 January."
    )


async def test_settings_entities_exist(hass, freezer):
    await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    assert hass.states.get("time.parcel_manager_morning_nudge").state == "08:15:00"
    assert hass.states.get("number.parcel_manager_forget_after").state == "7.0"
    assert hass.states.get("number.parcel_manager_wait_after_on_its_way").state == "2.0"
    assert hass.states.get("switch.parcel_manager_nudges").state == "on"
    assert hass.states.get("button.parcel_manager_open_gate_for_delivery") is not None


async def test_shop_email_read_by_ai_task(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T10:00:00+11:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    asked = []

    async def generate(call: ServiceCall):
        asked.append(call.data)
        return {"data": {"is_delivery_update": True, "shop": "Example Shop",
                         "status": "coming_today", "tracking_number": "33TEST0000009",
                         "expected_by": "", "same_as": "none", "contents": "Blue mug"}}

    hass.services.async_register("ai_task", "generate_data", generate, supports_response=SupportsResponse.ONLY)
    BODIES["9"] = "Your package (Blue mug) is out for delivery. Tracking: 33TEST0000009"
    hass.config_entries.async_update_entry(entry, options={**entry.data, "shop_reader": "ai_task.test_reader"})
    await hass.async_block_till_done()

    hass.bus.async_fire("imap_content", {"entry_id": IMAP_ID, "uid": "9", "sender": "shop@example.com",
                                         "subject": "Your order is out for delivery", "date": dt_util.now()})
    await hass.async_block_till_done()
    assert asked[0]["entity_id"] == "ai_task.test_reader"
    state = hass.states.get("sensor.parcel_manager_expected_parcels")
    assert state.state == "1"
    assert state.attributes["parcels"][0]["tracking"] == "33TEST0000009"
    assert len(phone) == 1  # coming today, after the morning check, gate closed
    assert "mug" not in phone[0].data["message"]  # contents are for voice only
    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert answer["parcels"][0]["contents"] == ["Blue mug"]
    assert "(Blue mug)" in answer["summary"]

    # Sign-in codes never reach the model.
    BODIES["10"] = "Your code is 000000"
    hass.bus.async_fire("imap_content", {"entry_id": IMAP_ID, "uid": "10", "sender": "x@example.com",
                                         "subject": "Sign-in code", "date": dt_util.now()})
    await hass.async_block_till_done()
    assert len(asked) == 1


async def test_gate_closing_with_parcel_nudges(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T10:00:00+11:00")
    hass.states.async_set(GATE, "open", {"friendly_name": "Test Gate"})
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    _email(hass, "1", "Your parcel from Example Shop is on its way")
    await hass.async_block_till_done()
    hass.states.async_set(GATE, "closed", {"friendly_name": "Test Gate"})
    await hass.async_block_till_done()
    assert phone == []  # on its way alone: no gate-close nudge

    hass.states.async_set(GATE, "open", {"friendly_name": "Test Gate"})
    _email(hass, "2", "Your parcel from Example Shop is coming today")
    await hass.async_block_till_done()
    assert phone == []  # gate open

    hass.states.async_set(GATE, "closed", {"friendly_name": "Test Gate"})
    await hass.async_block_till_done()
    assert len(phone) == 1
    # Open and close again straight away: cooldown, no second nudge.
    hass.states.async_set(GATE, "open", {"friendly_name": "Test Gate"})
    hass.states.async_set(GATE, "closed", {"friendly_name": "Test Gate"})
    await hass.async_block_till_done()
    assert len(phone) == 1
    assert hass.states.get("time.parcel_manager_on_the_way_nudges_until") is None


async def test_surprise_marked_early_stays_hidden(hass, freezer):
    phone, panels = await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    reply = await hass.services.async_call(
        DOMAIN, "mark_surprise", {"shop": "Example Shop"}, blocking=True, return_response=True
    )
    assert reply["result"] == "waiting"
    assert hass.states.get("sensor.parcel_manager_surprises").state == "1"

    _email(hass, "1", "Your parcel from Example Shop is coming today")
    await hass.async_block_till_done()
    listed = hass.states.get("sensor.parcel_manager_expected_parcels")
    assert listed.state == "1"
    assert listed.attributes["parcels"][0]["sender_name"] is None
    assert listed.attributes["parcels"][0]["tracking"] is None
    last = hass.states.get("sensor.parcel_manager_last_notice")
    assert last.state == "coming_today"
    assert "Example" not in str(last.attributes)
    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert answer["summary"] == "Coming today: a parcel."

    freezer.move_to(dt_util.parse_datetime("2027-01-04T08:15:10+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(phone) == 1 and "Example" not in phone[0].data["message"]
    assert "Example" not in panels[0].data["variables"]["message"]

    await hass.services.async_call(
        "button", "press", {"entity_id": "button.parcel_manager_clear_surprises"}, blocking=True
    )
    await hass.async_block_till_done()
    assert hass.states.get("sensor.parcel_manager_surprises").state == "0"
    listed = hass.states.get("sensor.parcel_manager_expected_parcels")
    assert listed.attributes["parcels"][0]["sender_name"] == "Example Shop"


async def test_ready_to_collect_alerts_then_reminds_until_collected(hass, freezer):
    phone, panels = await _setup(hass, freezer, "2027-01-04T10:00:00+11:00")
    hass.states.async_set(GATE, "open", {"friendly_name": "Test Gate"})
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    BODIES["c1"] = "Tracking number: 33TEST0000908\nCollect from: Example Post Shop\nCollect by: Fri 8 Jan"
    _email(hass, "c1", "Your parcel from Example Shop is ready to collect")
    await hass.async_block_till_done()
    assert len(phone) == 1  # gate open, still told
    assert phone[0].data["message"] == (
        "A parcel from Example Shop is ready to collect from Example Post Shop, by Friday 8 January."
    )
    assert "actions" not in phone[0].data["data"]
    assert panels[-1].data["variables"]["message"] == phone[0].data["message"]
    state = hass.states.get("sensor.parcel_manager_expected_parcels")
    assert state.state == "0"  # not coming to the door
    assert state.attributes["ready_to_collect"][0]["collect_place"] == "Example Post Shop"

    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert answer["waiting_to_collect"][0]["tracking_end_spoken"] == "0, 9, 0, 8"
    assert "Waiting to be collected" in answer["summary"]

    # Next morning: reminder, gate open or not, and no gate nudge.
    freezer.move_to(dt_util.parse_datetime("2027-01-05T08:15:10+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(phone) == 2 and phone[1].data["message"].startswith("There's still a parcel")

    reply = await hass.services.async_call(
        DOMAIN, "mark_collected", {"tracking_end": "0908"}, blocking=True, return_response=True
    )
    assert reply["result"] == "collected"
    freezer.move_to(dt_util.parse_datetime("2027-01-06T08:15:10+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(phone) == 2  # no more reminders


async def test_missed_then_ready_to_collect(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T11:00:00+11:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    BODIES["m1"] = "Tracking number: 33TEST0000777"
    _email(hass, "m1", "We missed you: your parcel from Example Shop")
    await hass.async_block_till_done()
    assert len(phone) == 1  # missed alert (can't tell who's home: home wording)
    assert phone[0].data["message"].startswith("Oh no, it looks like we've missed a parcel")
    assert phone[0].data["data"] == {"tag": "parcel-manager-news"}
    phone.clear()
    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert answer["missed"][0]["tracking_end"] == "0777"
    assert "Missed delivery" in answer["summary"]
    BODIES["m2"] = "Tracking number: 33TEST0000777\nCollect from: Example Post Shop"
    _email(hass, "m2", "Your parcel from Example Shop is ready to collect")
    await hass.async_block_till_done()
    assert len(phone) == 1 and "Example Post Shop" in phone[0].data["message"]
    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert answer["missed"] == [] and len(answer["waiting_to_collect"]) == 1


async def test_missed_and_delivered_while_everyone_is_out(hass, freezer):
    phone, panels = await _setup(hass, freezer, "2027-01-04T11:00:00+11:00")
    hass.states.async_set("zone.home", "0")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    BODIES["a1"] = "Tracking number: 33TEST0000555"
    _email(hass, "a1", "We missed you: your parcel from Example Shop")
    await hass.async_block_till_done()
    assert len(phone) == 1 and "came while everyone was out" in phone[0].data["message"]
    assert panels == []  # nobody home: panels stay quiet
    BODIES["a2"] = "Tracking number: 33TEST0000555\nDelivered."
    _email(hass, "a2", "Your parcel from Example Shop has been delivered")
    await hass.async_block_till_done()
    assert len(phone) == 2 and phone[1].data["message"] == (
        "A parcel from Example Shop was delivered while everyone was out."
    )
    assert panels == []

    hass.states.async_set("zone.home", "1")  # someone home: delivered says nothing
    BODIES["a3"] = "Tracking number: 33TEST0000556\nExpected delivery: By Friday 08 Jan 2027"
    _email(hass, "a3", "Your parcel from Example Shop is on its way")
    BODIES["a4"] = "Tracking number: 33TEST0000556\nDelivered."
    _email(hass, "a4", "Your parcel from Example Shop has been delivered")
    await hass.async_block_till_done()
    assert len(phone) == 2


async def test_last_email_says_why_without_the_subject(hass, freezer):
    await _setup(hass, freezer, "2027-01-04T11:00:00+11:00")
    BODIES["c1"] = "Your sign-in code is 987654."
    hass.bus.async_fire(
        "imap_content",
        {"entry_id": IMAP_ID, "uid": "c1", "sender": "Example <no-reply@login.example>",
         "subject": "Your code 987654", "date": dt_util.now(), "initial": False},
    )
    await hass.async_block_till_done()
    state = hass.states.get("sensor.parcel_manager_last_email")
    assert state.state == "ignored"
    assert state.attributes["reason"] == "no_shop_reader"
    assert state.attributes["from"] == "login.example"
    assert "987654" not in str(state.attributes)

    _email(hass, "1", "Your parcel from Example Shop is on its way")
    await hass.async_block_till_done()
    state = hass.states.get("sensor.parcel_manager_last_email")
    assert state.state == "read" and state.attributes["kind"] == "on_the_way"


async def test_overdue_coming_today_nudges_next_morning(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T11:00:00+11:00")
    BODIES["o1"] = "Your parcel 33TEST0000888 is coming today."
    _email(hass, "o1", "Your parcel from Example Shop is coming today")
    await hass.async_block_till_done()
    phone.clear()
    freezer.move_to(dt_util.parse_datetime("2027-01-05T08:15:10+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(phone) == 1 and "Example Shop" in phone[0].data["message"]


async def test_gate_close_after_hours_says_nothing(hass, freezer):
    phone, panels = await _setup(hass, freezer, "2027-01-04T10:00:00+11:00")
    hass.states.async_set(GATE, "open", {"friendly_name": "Test Gate"})
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    _email(hass, "2", "Your parcel from Example Shop is coming today")
    await hass.async_block_till_done()
    freezer.move_to(dt_util.parse_datetime("2027-01-04T21:16:00+11:00"))
    hass.states.async_set(GATE, "closed", {"friendly_name": "Test Gate"})
    await hass.async_block_till_done()
    assert phone == [] and panels == []  # 9:16 PM: outside delivery hours

    hass.states.async_set(GATE, "open", {"friendly_name": "Test Gate"})
    await hass.async_block_till_done()
    await hass.services.async_call(
        "time", "set_value",
        {"entity_id": "time.parcel_manager_deliveries_until", "time": "22:00:00"},
        blocking=True,
    )
    hass.states.async_set(GATE, "closed", {"friendly_name": "Test Gate"})
    await hass.async_block_till_done()
    assert len(phone) == 1  # the setting moved the end of delivery hours


async def test_second_copy_of_a_notice_does_nothing(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T11:00:00+11:00")
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    for uid in ("r1", "r2"):  # AusPost's copy, then a forwarded copy
        BODIES[uid] = "Tracking number: 33TEST0000999\nCollect from: Example Post Shop"
        _email(hass, uid, "Your parcel from Example Shop is ready to collect")
        await hass.async_block_till_done()
    assert len(phone) == 1
    assert hass.states.get("sensor.parcel_manager_last_email").attributes["reason"] == "repeat"
    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert len(answer["waiting_to_collect"]) == 1


async def test_reused_uid_with_a_new_date_is_read(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T11:00:00+11:00")
    _email(hass, "1", "Your parcel from Example Shop is on its way")
    await hass.async_block_till_done()
    freezer.move_to(dt_util.parse_datetime("2027-01-05T11:00:00+11:00"))
    BODIES["1"] = "Tracking number: 33TEST0000001\nCollect from: Example Post Shop"
    _email(hass, "1", "Your parcel from Example Shop is ready to collect")  # same uid, new email
    await hass.async_block_till_done()
    assert len(phone) == 1 and "ready to collect" in phone[0].data["message"]


async def test_collected_while_out_clears_without_delivered_alert(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T11:00:00+11:00")
    hass.states.async_set("zone.home", "0")
    BODIES["c1"] = "Tracking number: 33TEST0000777\nCollect from: Sampletown Post Office"
    _email(hass, "c1", "Your parcel from Example Shop is ready to collect")
    await hass.async_block_till_done()
    sent = len(phone)  # the ready to collect alert
    BODIES["c2"] = "Tracking number: 33TEST0000777"
    _email(hass, "c2", "Your parcel from Example Shop has been collected")
    await hass.async_block_till_done()
    assert len(phone) == sent  # picking it up isn't "delivered while everyone was out"
    assert hass.states.get("sensor.parcel_manager_expected_parcels").state == "0"


async def test_shop_reader_ready_to_collect_keeps_place_for_a_surprise(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T10:00:00+11:00")
    entry = hass.config_entries.async_entries(DOMAIN)[0]

    async def generate(call: ServiceCall):
        return {"data": {"is_delivery_update": True, "shop": "Example Shop",
                         "status": "awaiting_collection", "tracking_number": "33TEST0000888",
                         "expected_by": "", "same_as": "none", "contents": "",
                         "collect_from": "Sampletown Post Office, 1 Sample St", "collect_by": ""}}

    hass.services.async_register("ai_task", "generate_data", generate, supports_response=SupportsResponse.ONLY)
    hass.config_entries.async_update_entry(entry, options={**entry.data, "shop_reader": "ai_task.test_reader"})
    await hass.async_block_till_done()
    await hass.services.async_call(DOMAIN, "mark_surprise", {"shop": "Example Shop"}, blocking=True, return_response=True)
    BODIES["r1"] = "Awaiting collection\nTracking number: 33TEST0000888\nCollect from: Sampletown Post Office\n1 Sample St"
    hass.bus.async_fire("imap_content", {"entry_id": IMAP_ID, "uid": "r1", "sender": "someone@example.com",
                                         "subject": "Fwd: Your parcel is ready to collect", "date": dt_util.now()})
    await hass.async_block_till_done()
    waiting = hass.states.get("sensor.parcel_manager_expected_parcels").attributes["ready_to_collect"]
    assert waiting[0]["collect_place"] == "Sampletown Post Office, 1 Sample St"
    assert waiting[0]["sender_name"] is None  # still a surprise
    assert any("Sampletown Post Office" in c.data["message"] for c in phone)
    assert not any("Example" in c.data["message"] for c in phone)


async def test_reminder_skips_alert_day_and_uses_checked_fresh_words(hass, freezer):
    phone, panels = await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    lines = ["Still waiting for you at Example Post Shop, that parcel is!", "A parcel is still waiting."]

    async def generate(call: ServiceCall):
        return {"data": {"line": lines.pop(0)}}

    hass.services.async_register("ai_task", "generate_data", generate, supports_response=SupportsResponse.ONLY)
    hass.config_entries.async_update_entry(entry, options={**entry.data, "shop_reader": "ai_task.test_reader"})
    await hass.async_block_till_done()
    BODIES["w1"] = "Tracking number: 33TEST0000911\nCollect from: Example Post Shop"
    _email(hass, "w1", "Your parcel from Example Shop is ready to collect")
    await hass.async_block_till_done()
    assert len(phone) == 1  # the alert, before 8:15

    freezer.move_to(dt_util.parse_datetime("2027-01-04T08:15:10+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert len(phone) == 1  # same day: no reminder

    freezer.move_to(dt_util.parse_datetime("2027-01-05T08:15:10+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    assert phone[1].data["message"] == "Still waiting for you at Example Post Shop, that parcel is!"
    assert panels[-1].data["variables"]["message"] == phone[1].data["message"]

    freezer.move_to(dt_util.parse_datetime("2027-01-06T08:15:10+11:00"))
    async_fire_time_changed(hass)
    await hass.async_block_till_done()
    # The second line left out the place, so the plain words are used.
    assert phone[2].data["message"] == (
        "There's still a parcel from Example Shop waiting to be picked up from Example Post Shop."
    )


async def test_two_parcels_from_one_shop_stay_apart_and_one_is_a_surprise(hass, freezer):
    phone, _ = await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    status = {"s": "on_the_way"}

    async def generate(call: ServiceCall):  # a reader that leaves out order and items
        return {"data": {"is_delivery_update": True, "shop": "Example Shop", "status": status["s"],
                         "tracking_number": "", "order_number": "", "contents": "", "same_as": "none"}}

    hass.services.async_register("ai_task", "generate_data", generate, supports_response=SupportsResponse.ONLY)
    hass.config_entries.async_update_entry(entry, options={**entry.data, "shop_reader": "ai_task.test_reader"})
    await hass.async_block_till_done()

    def shop_email(uid, subject, body):
        BODIES[uid] = body
        hass.bus.async_fire("imap_content", {"entry_id": IMAP_ID, "uid": uid, "sender": "shop@example.com",
                                             "subject": subject, "date": dt_util.now()})

    shop_email("o1", "Shipped: 'Rocket Socks Large...'", "Order # 111-0000001-0000001 has shipped.")
    shop_email("o2", "Shipped: 'Teapot Blue Ceramic'", "Order # 222-0000002-0000002 has shipped.")
    await hass.async_block_till_done()
    assert hass.states.get("sensor.parcel_manager_expected_parcels").state == "2"

    reply = await hass.services.async_call(
        DOMAIN, "mark_surprise", {"shop": "Example Shop", "item": "teapot blue"}, blocking=True, return_response=True
    )
    assert reply["result"] == "marked"
    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert sorted(str(p["contents"]) for p in answer["parcels"]) == ["['Rocket Socks Large']", "[]"]

    status["s"] = "delivered"
    shop_email("o3", "Delivered: order # 111-0000001-0000001", "Your package was delivered.")
    await hass.async_block_till_done()
    left = hass.states.get("sensor.parcel_manager_expected_parcels")
    assert left.state == "1" and left.attributes["parcels"][0]["sender_name"] is None  # the surprise is left


async def test_who_its_for_from_mailbox_and_from_voice(hass, freezer):
    await _setup(hass, freezer, "2027-01-04T07:00:00+11:00")
    entry = hass.config_entries.async_entries(DOMAIN)[0]
    hass.config_entries.async_update_entry(
        entry, options={**entry.data, "people": "Sam: sam@example.com\nAlex: alex@example.com"}
    )
    await hass.async_block_till_done()

    # Auto-forwarded from Sam's mailbox: the headers keep where it was first sent.
    BODIES["w1"] = "Tracking number: 33TEST0000041\nExpected delivery: By Friday 08 Jan 2027"
    hass.bus.async_fire("imap_content", {
        "entry_id": IMAP_ID, "uid": "w1", "sender": SENDER, "date": dt_util.now(),
        "subject": "Your parcel from Example Shop is on its way",
        "headers": {"To": ("Sam <sam+shop@example.com>",), "X-Forwarded-To": ("parcels@example.org",)},
    })
    # From a shared mailbox nobody is listed for: stays unknown.
    BODIES["w2"] = "Tracking number: 33TEST0000042\nExpected delivery: By Friday 08 Jan 2027"
    hass.bus.async_fire("imap_content", {
        "entry_id": IMAP_ID, "uid": "w2", "sender": SENDER, "date": dt_util.now(),
        "subject": "Your parcel from Other Shop is on its way",
        "headers": {"To": ("family@example.com",)},
    })
    await hass.async_block_till_done()
    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert "a parcel addressed to Sam from Example Shop" in answer["summary"]
    assert {p["sender_name"]: p["for"] for p in answer["parcels"]} == {"Example Shop": "Sam", "Other Shop": None}

    reply = await hass.services.async_call(
        DOMAIN, "mark_for", {"shop": "Other Shop", "person": "Alex"}, blocking=True, return_response=True
    )
    assert reply["result"] == "marked" and "for Alex" in reply["reply_with"]
    reply = await hass.services.async_call(
        DOMAIN, "mark_surprise", {"shop": "Example Shop", "for_person": "Alex"}, blocking=True, return_response=True
    )
    assert reply["result"] == "marked"
    answer = await hass.services.async_call(DOMAIN, "expected", {}, blocking=True, return_response=True)
    assert "a parcel for Alex from Other Shop" in answer["summary"]
    assert "Example Shop" not in answer["summary"] and answer["summary"].count("Alex") == 1
    attrs = hass.states.get("sensor.parcel_manager_expected_parcels").attributes["parcels"]
    assert sorted(str(p["for"]) for p in attrs) == ["Alex", "None"]  # the surprise's name is hidden
