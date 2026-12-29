"""Node: email body -> plain text.

In:  the body as it came from the mailbox (plain text or HTML)
Out: plain text with tags removed, entities decoded and spaces collapsed

Carrier readers only ever see the output, so they can match plain phrases
like "Expected delivery" without caring how the email was built.
"""

from __future__ import annotations

import html
import re

_DROP_BLOCKS = re.compile(r"<(style|script|head)[^>]*>.*?</\1>", re.I | re.S)
_BREAKS = re.compile(r"<\s*(br|/p|/div|/tr|/td|/li|/h\d)[^>]*>", re.I)
_TAGS = re.compile(r"<[^>]+>")
_SPACES = re.compile(r"[ \t\u00a0]+")
_BLANK_LINES = re.compile(r"\n\s*\n+")


def clean_text(body: str | None) -> str:
    """Return the body as readable plain text."""
    if not body:
        return ""
    text = _DROP_BLOCKS.sub(" ", body)
    text = _BREAKS.sub("\n", text)
    text = _TAGS.sub(" ", text)
    text = html.unescape(text)
    text = _SPACES.sub(" ", text)
    text = _BLANK_LINES.sub("\n", text)
    return "\n".join(line.strip() for line in text.splitlines()).strip()
