# Parcel Manager

A Home Assistant integration that keeps a list of parcels on their way, read from the carrier's notification emails, and nudges you to open the gate before the driver turns up.

It exists because drivers often won't get out of the van when the gate is shut, and the carrier's "coming today" alert can land as the van arrives. So Parcel Manager nudges every morning while a parcel is on its way, not just on the day it's due. The carrier's date is only a latest date, and parcels often come days early.

**The gate never opens or closes by itself.** It only opens when someone taps **Open for delivery**.

Carriers: Australia Post. Others can be added as one small reader each (see Layout).

## How it works

1. The carrier sends delivery notices to a mailbox used only for them. Most carriers let you add a second address that gets a copy.
2. Home Assistant's built-in [IMAP integration](https://www.home-assistant.io/integrations/imap/) watches that mailbox. Parcel Manager reads each new email from it. The mailbox is never changed: nothing is marked read, moved or deleted.
3. "On its way" adds a parcel to the list. "Coming today" marks it as due today. "Delivered", "attempted delivery" and "awaiting collection" take it off the list. Return notices are ignored.
4. **Morning nudge.** Each day at the morning nudge time, if any parcel is on its way and the gate is closed, the picked phones get a notification with an **Open for delivery** button and the panel script runs with the same message.
5. **Same-day nudge.** A "coming today" notice, or an "on its way" notice due by today, that lands after the morning nudge sends the same nudge straight away.

There's no nudge while the gate is open.

## What you need

- A mailbox that only gets carrier notices, with IMAP access (e.g. an app password)
- The IMAP integration set up for it
- A `cover` for the gate whose state reads the gate's position sensor
- Optional: Home Assistant Companion app phones; a script with a `message` field for panels or speakers

## Install

1. Add this repository to HACS as a custom **Integration** repository and download it.
2. Restart Home Assistant.
3. Set up the IMAP integration for the parcel mailbox. The default search (unread) and folder (INBOX) are fine. Parcel Manager fetches the full email itself, so you don't need to tick any message data.
4. **Settings > Devices & services > Add integration > Parcel Manager.**

## Configure

| Setting | What it does |
| --- | --- |
| Mailbox (IMAP entry) | The IMAP entry for the parcel mailbox |
| Gate | The gate to check and open |
| Phones | Companion app phones that get the nudge with the Open for delivery button |
| Panel announcement script | Optional. Run with `message` set to the nudge text |

## Entities

All entities are on one **Parcel Manager** device.

| Entity | Type | Meaning |
| --- | --- | --- |
| Expected parcels | sensor | Number of parcels on the way. The `parcels` attribute lists them: who from, status, due by, tracking |
| Last notice | sensor | Kind of the last carrier email read (on its way, coming today, delivered...), with its subject and time |
| Open gate for delivery | button | Opens the gate (only if it's closed) |
| Clear parcel list | button (config) | Forgets every listed parcel, e.g. after a misread |
| Nudges | switch (config) | Off = keep tracking, but nudge nobody |
| Morning nudge | time (config) | Time of the daily nudge. Default 08:15 |
| Forget after | number (config) | Days after a parcel's due-by date (or its last notice, when undated) before it's dropped, so a lost "delivered" email can't nudge forever. 0 = never. Default 7 |

The settings remember their values across restarts.

## Action: `parcel_manager.expected`

Read-only. Returns `summary` (a short spoken answer such as "Coming today: a parcel from Example Shop. Also on its way: a parcel from Sample Store, due by Friday 8 January."), `count` and `parcels`. A script that calls it and returns the summary lets a voice assistant answer "is anything coming today?" or "when's my next parcel?".

```yaml
sequence:
  - action: parcel_manager.expected
    response_variable: parcels
  - stop: ""
    response_variable: parcels
```

## Security

- The phone button needs the phone to be unlocked before it runs.
- The button only works on the day its nudge was sent, so an old notification can't open the gate.
- Anyone who can email the mailbox could add a parcel and trigger a nudge, but that's all: opening still needs a person to tap.

## Layout

The code is a set of small single-purpose nodes wired together in `pipeline.py`. Each file starts with what it takes in and what it gives out.

```
custom_components/parcel_manager/
  __init__.py          set up: manager, entities, action
  pipeline.py          wiring only: events and clock -> nodes -> entities and adapters
  config_flow.py       the setup / Configure form
  services.py          the parcel_manager.expected action
  entity.py            base entity (one device)
  sensor.py button.py switch.py time.py number.py   the entities
  nodes/               pure rules, no Home Assistant code
    notice.py          the Email and Notice shapes, notice kinds
    clean_text.py      email HTML -> plain text
    carriers/          one reader per carrier: email -> Notice
      __init__.py      the list of readers (add a carrier here)
      auspost.py       Australia Post
    ledger.py          parcel list: apply a notice, age out stale parcels
    expected.py        which parcels count as on their way
    nudge.py           when to nudge
    message.py         the nudge's words
    answer.py          the spoken summary for voice
    open_action.py     the dated Open for delivery button id
  adapters/            the only code that talks to Home Assistant
    imap.py            imap_content event -> Email (fetches the full body)
    storage.py         saving state across restarts
    gate.py            gate closed? name, open
    notify.py          phones and panel script
```

**Adding a carrier:** add `nodes/carriers/<carrier>.py` with a `read(email)` that returns a `Notice` (or `None` for other senders), add it to `READERS`, and add tests.

## Tests

- `pytest tests`: the nodes, without Home Assistant.
- `pytest -c tests_ha/pytest.ini tests_ha`: end to end in a test Home Assistant (needs `pytest-homeassistant-custom-component`).
