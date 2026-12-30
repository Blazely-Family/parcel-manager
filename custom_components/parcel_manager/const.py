"""Constants: the integration's names, Configure keys and defaults."""

from __future__ import annotations

DOMAIN = "parcel_manager"
NAME = "Parcel Manager"

# Configure (config entry data / options)
CONF_IMAP_ENTRY = "imap_entry"  # the IMAP config entry that reads the mailbox
CONF_GATE = "gate"  # cover to check and open
CONF_PHONES = "phones"  # notify.mobile_app_* action names
CONF_PANEL_SCRIPT = "panel_script"  # script with a `message` field
CONF_SHOP_READER = "shop_reader"  # optional AI Task entity for shop emails
CONF_PEOPLE = "people"  # optional: "Name: address, other name" per line (nodes/recipient.py)

# Settings on the device page (saved by adapters/storage.py)
DEFAULT_NUDGE_TIME = "08:15:00"
DEFAULT_DELIVERY_START = "07:00:00"  # straight-away nudges only in delivery hours
DEFAULT_DELIVERY_END = "18:00:00"
DEFAULT_FORGET_AFTER_DAYS = 7
DEFAULT_ON_THE_WAY_WAIT_DAYS = 2  # morning nudges for "on its way" start after this
GATE_CLOSE_COOLDOWN_MINUTES = 30  # at most one gate-close nudge this often

OPEN_ACTION_TITLE = "Open for delivery"

TICK_SECONDS = 30
