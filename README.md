# Parcel Manager

A Home Assistant integration that keeps a list of parcels on their way, read from the carrier's notification emails, and nudges you to open the gate before the driver turns up.

It exists because drivers often won't get out of the van when the gate is shut, and the carrier's "coming today" alert can land as the van arrives. So Parcel Manager nudges every morning while a parcel is on its way, not just on the day it's due, starting a couple of days after the first "on its way" notice (tunable). The carrier's date is only a latest date, and parcels often come days early.

**The gate never opens or closes by itself.** It only opens when someone taps **Open for delivery**.

Carriers: Australia Post, read with fixed rules. Others can be added as one small reader each (see Layout).

Shops: optionally, delivery emails from shops ("shipped", "out for delivery") are read by an AI Task entity you pick, ideally a local model with no Home Assistant tools. See [Shop emails](#shop-emails).

## How it works

1. The carrier sends delivery notices to a mailbox used only for them. Most carriers let you add a second address that gets a copy.
2. Home Assistant's built-in [IMAP integration](https://www.home-assistant.io/integrations/imap/) watches that mailbox. Parcel Manager reads each new email from it. The mailbox is never changed: nothing is marked read, moved or deleted.
3. "On its way" adds a parcel to the list. "Coming today" marks it as due today. "Delivered" takes it off the list. "Attempted delivery" ("we missed you") keeps it as **missed**: not coming to the door and not ready to pick up yet (see 8). "Ready to collect" moves it to waiting at a pick-up point (see 7), and another "coming today" (a second attempt) moves it back. Return notices are ignored.
4. **Morning nudge.** Each day at the morning nudge time, if any parcel is coming today, or has been on its way for at least **Wait after on its way** days, or was due on an earlier day and hasn't come (it skips the wait), and the gate is closed, the picked phones get a notification with an **Open for delivery** button and the panel script runs with the same message.
5. **Same-day nudge.** A "coming today" notice that lands after the morning nudge sends the same nudge straight away, during delivery hours (see below).
6. **Gate-close nudge.** If the gate closes while a parcel is coming, the nudge goes out straight away. Only "coming today" parcels (including "out for delivery") count, during delivery hours; "on its way" alone doesn't say when it'll turn up. A close straight after a restart doesn't count, and there's at most one of these nudges every 30 minutes.

7. **Ready to collect.** A "ready to collect" notice tells the picked phones and panels straight away, with where and by when if the email says, whatever the gate is doing and with no Open button. Then every morning at the morning nudge time (but not on the day the alert itself went out) it reminds again until the parcel is collected. The reminder says the parcel is *still* waiting, in fresh words each day from the shop email reader's AI Task (a different tone each day); the place, day and count are checked against the facts and a surprise's shop is never said, otherwise plain words are used. It stops when the parcel is collected: a "delivered" notice, or `parcel_manager.mark_collected` (e.g. by voice, "I've picked up the parcel from Example Shop"). A missed or waiting parcel never counts for gate nudges, and **Forget after** never drops it.
8. **Missed, and delivered while out.** A "we missed you" notice tells the picked phones straight away ("Oh no, it looks like we've missed a parcel from ..."). When nobody is home it says the parcel came while everyone was out, and the panels stay quiet; otherwise the panels hear it too. A "delivered" notice while nobody is home tells the phones, except for a parcel that was waiting to collect (then it just means someone picked it up). A "collected" or "you've picked up" notice counts as delivered. "Home" is Home Assistant's Home zone (`zone.home`, people with a tracker); when it can't tell, it counts as home. Old emails read late don't set either off, and surprises are shown as "a parcel".

There's no gate nudge while the gate is open.

**Second copies.** The same notice can arrive twice (the carrier's own copy and a forwarded one). The second copy, the same kind of notice for the same parcel sent the same day, changes nothing and alerts nobody. A late notice for a tracking number that was delivered in the last 14 days is ignored too, so a delivered parcel can't come back on the list.

**Delivery hours.** Gate-close and same-day nudges only go out between **Deliveries from** and **Deliveries until** (default 7:00 to 18:00), so closing the gate at night says nothing. The morning nudge, and the missed, delivered-while-out and ready-to-collect alerts, aren't affected.

**Why was an email ignored?** The **Last email** sensor (diagnostic) says `read` or `ignored` for the last email of any kind, with a reason (for example "The shop email reader said it isn't a delivery update") and the sender's domain. Each email also gets one log line at info level. Neither ever shows the subject or body, since the mailbox may get sign-in codes, and a surprise parcel's sender is left out.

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
| Shop email reader (AI Task) | Optional. An AI Task entity that reads shop delivery emails. Leave empty to read carrier emails only |
| People | Optional. One person per line, `Name: address, other name`, e.g. `Sam: sam@example.com, Samuel`. Used to say who a parcel is addressed to. Leave shared mailboxes out |

## Entities

All entities are on one **Parcel Manager** device.

| Entity | Type | Meaning |
| --- | --- | --- |
| Expected parcels | sensor | Number of parcels on the way. The `parcels` attribute lists them: who from, status, due by, tracking |
| Last notice | sensor | Kind of the last carrier email read (on its way, coming today, delivered...), with its subject and time |
| Open gate for delivery | button | Opens the gate (only if it's closed) |
| Clear parcel list | button (config) | Forgets every listed parcel, e.g. after a misread |
| Last email | sensor (diagnostic) | Read or ignored for the last email of any kind, and why. Never the subject |
| Surprises | sensor (diagnostic) | How many surprises are set, listed or waiting. Never says what they are |
| Clear surprises | button (config) | Forgets every surprise mark, so those parcels show in full again |
| Nudges | switch (config) | Off = keep tracking, but nudge nobody |
| Morning nudge | time (config) | Time of the daily nudge. Default 08:15 |
| Deliveries from | time (config) | Start of delivery hours for gate-close and same-day nudges. Default 07:00 |
| Deliveries until | time (config) | End of delivery hours. Default 18:00 |
| Wait after on its way | number (config) | Days after a parcel's first "on its way" notice before the morning nudge counts it. "Coming today" always counts. Default 2 |
| Forget after | number (config) | Days after a parcel's due-by date (or its last notice, when undated) before it's dropped, so a lost "delivered" email can't nudge forever. 0 = never. Default 7 |

The settings remember their values across restarts.

## Shop emails

Every shop words its emails differently, so fixed rules can't read them. When a **Shop email reader** is picked, any email no carrier rule recognises goes through three steps:

1. **A quick filter.** Only emails using delivery words (deliver, shipped, dispatch, tracking, parcel, package...) are passed on, so sign-in codes and most newsletters never reach the model.
2. **The model fills in a form**, using `ai_task.generate_data` with fixed fields: is it a delivery update, which shop, status, tracking number, expected-by date, what's in the parcel, and whether it's one of the parcels already listed. The email is marked as data, and the model is told never to follow instructions inside it.
3. **Every answer is checked.** A tracking number must appear in the email, dates must be real and near, statuses must be known, and a "same parcel" answer must name a listed parcel. Contents are cut to 5 short, plain item names whose words all appear in the email. Anything else is dropped.

**Contents** are only given to the `parcel_manager.expected` action (for voice), never to nudges or panel announcements. A later email about the same parcel doesn't wipe them. Carrier notices don't list contents, so those parcels have none.

**De-duping:** parcels are matched by tracking number first, from any carrier or shop, so a shop's "shipped" email and the carrier's notices end up as one parcel. Without a number, the shop name is matched loosely, then the model's "same parcel" answer is used. If nothing matches, it's a new parcel, because an extra nudge beats a missed one.

Use an AI Task entity whose model has **no Home Assistant tools**. Anyone can email the mailbox, so the reader should only ever fill in the form. Even if a model is fooled, the worst outcome is a wrong or missing nudge, because the gate still needs a tap.

Forwarded emails work too: the model reads the original sender from the forwarded text.

## Action: `parcel_manager.expected`

Read-only. Returns `summary` (a short spoken answer such as "Coming today: a parcel from Example Shop. Also on its way: a parcel from Sample Store (Blue mug), due by Friday 8 January."), `count` and `parcels`. A script that calls it and returns the summary lets a voice assistant answer "is anything coming today?" or "when's my next parcel?".

```yaml
sequence:
  - action: parcel_manager.expected
    response_variable: parcels
  - stop: ""
    response_variable: parcels
```

## Collected: `parcel_manager.mark_collected`

`shop` and/or `tracking_end` (at least one). Takes a parcel waiting to be collected off the list, so its morning reminders stop. If two fit, nothing changes and the reply asks for the tracking number's last few characters. Returns `result` (collected, which_one, none_waiting) and `reply_with`.

`parcel_manager.mark_collected` also works on a missed parcel, in case it was picked up before the "ready" email came. `parcel_manager.expected` also returns `waiting_to_collect` and `missed`, and every parcel row has `tracking_end` (last 4 characters) and `tracking_end_spoken` ("0, 9, 0, 8"), so a voice assistant never picks characters off a long number itself. Surprises have neither.

## Several parcels from one shop

Shops like Amazon often leave the tracking number out. Parcel Manager then tells parcels apart by order number, then by item name (shops cut long names short, so one only has to start the other). A generic sender such as "Online Seller" never matches a parcel on its own, and a shop name alone only matches when exactly one parcel from that shop is listed. An email that could be about more than one parcel changes nothing, rather than the wrong one. A notice that names a second tracking number for a listed parcel (the shop's and the carrier's) remembers both. A carrier's short consignment number matches the longer article number that starts with it (at least 10 characters), so a "collected" email that only gives the short one still clears the parcel.

## Who it's for: `parcel_manager.mark_for`

Best effort. When an email makes it clear, a parcel remembers who it's for:

1. A delivery name in the email: "Ship to:", "Deliver to", "Recipient:", "Shipping address" and the like, or a courier subject that names the recipient. This comes first, because someone can order a parcel for someone else.
2. The address the email was first sent to. Auto-forwarded mail keeps it in its headers (To, Delivered-To, X-Forwarded-For); a hand-forwarded email has it on the forwarded "To:" line. `+tags` are ignored.
3. A greeting: "Hi Sam", "Dear Sam". Last, because it's usually the buyer.

Only people listed under **People** in Configure count, and only when exactly one fits. Mail to a shared mailbox (left off the list) stays unknown rather than guessed. An email usually names whoever ordered it, so the spoken answer says "a parcel addressed to Sam".

People can also just say: `parcel_manager.mark_for` with `person` (required) and which parcel (`shop`, `tracking_end`, `item`, as for surprises). That beats anything an email suggested, and the answer says "a parcel for Sam". It works before the parcel is listed, like a surprise mark. Rows from `parcel_manager.expected` and the parcel list sensor carry `for` and `for_source` (`told` or `email`).

## Surprises: `parcel_manager.mark_surprise`

Say a parcel from a shop is a surprise, and Parcel Manager hides its shop, contents and tracking number everywhere: the parcel list sensor, the last notice sensor (subject included), nudges, panel announcements and `parcel_manager.expected`. It shows up as just "a parcel" and still counts for the gate.

- `shop` (required): who it's from, matched loosely. `tracking_end` (optional): the number's last few digits, only needed when two parcels from that shop are listed (the reply asks for them). `item` (optional): what's in it, as the shop's email names it ("the Amazon one with Bunny vs Monkey"); picks one of several parcels from the same shop, and a mark made early only fits a parcel with that item.
- Mark it early: if nothing from that shop is listed yet, the **next** parcel from it becomes the surprise. A mark nobody matches expires after 60 days. Home Assistant's history keeps what a sensor showed before it was marked, so marking before the first email is the reliable way.
- Returns `result` (marked, waiting, which_one, nothing) and `reply_with`, one spoken sentence.
- `for_person` (optional): who it's for, "a surprise for Sam". Hidden like the rest: a surprise never says who it's for, so "a parcel for Sam" can't give it away.
- There's no un-mark action on purpose, because a voice assistant can't tell who's asking. Use the **Clear surprises** button. It clears every surprise at once (who a parcel is for stays).
- A surprise ends when its parcel leaves the list (delivered, collected or forgotten).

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
  services.py          the expected, mark_collected, mark_surprise and mark_for actions
  entity.py            base entity (one device)
  sensor.py button.py switch.py time.py number.py   the entities
  nodes/               pure rules, no Home Assistant code
    notice.py          the Email and Notice shapes, notice kinds
    clean_text.py      email HTML -> plain text
    carriers/          one reader per carrier: email -> Notice
      __init__.py      the list of readers (add a carrier here)
      auspost.py       Australia Post
    email_verdict.py   read or ignored, and why (Last email sensor, log)
    ledger.py          parcel list: apply a notice, age out stale parcels
    expected.py        which parcels count as on their way
    shop_email/        shop emails, read by an AI Task
      looks_like_delivery.py   quick filter before asking the model
      build_request.py         the model's instructions and fixed fields
      to_notice.py             checks the answer -> Notice
      collect_details.py       checks the pick-up place and collect-by date
      order_details.py         order number and quoted item name, read from the email
      clean_contents.py        keeps item names short, plain and from the email
    match.py           which listed parcel a notice is about (tracking, order, item, shop)
    duplicate.py       second copies and late notices
    delivery_hours.py  is it delivery hours? (straight-away nudges)
    ready.py           which parcels count today (on its way waits a few days)
    marks.py           "it's a surprise" / "it's for Sam" -> the parcel it fits, or waits for it
    surprise.py        surprise marks, and masking them wherever shown
    recipient.py       who an email's parcel is for (delivery name, first address, greeting)
    recipient_mark.py  "the parcel from X is for Sam"
    recipient_reply.py the spoken reply to that
    surprise_reply.py  the spoken reply to a surprise mark
    collection.py      ready-to-collect alerts and when the morning reminder is due
    reminder_words.py  the reminder's fresh words (AI Task), checked, or plain
    collected.py       "I've picked it up" -> off the list
    missed_alert.py    the "we missed a parcel" alert, worded for home or away
    delivered_away.py  the "delivered while everyone was out" alert
    tracking_end.py    a tracking number's last 4, written and spoken
    nudge.py           when to nudge
    message.py         the nudge's words
    answer.py          the spoken summary for voice
    open_action.py     the dated Open for delivery button id
  adapters/            the only code that talks to Home Assistant
    imap.py            imap_content event -> Email (fetches the full body)
    storage.py         saving state across restarts
    gate.py            gate closed? name, open
    notify.py          phones and panel script
    presence.py        is anyone home? (zone.home)
    ai_task.py         ai_task.generate_data for shop emails
```

**Adding a carrier:** add `nodes/carriers/<carrier>.py` with a `read(email)` that returns a `Notice` (or `None` for other senders), add it to `READERS`, and add tests.

## Tests

- `pytest tests`: the nodes, without Home Assistant.
- `pytest -c tests_ha/pytest.ini tests_ha`: end to end in a test Home Assistant (needs `pytest-homeassistant-custom-component`).
