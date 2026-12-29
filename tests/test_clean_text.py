"""Tests for turning email HTML into plain text."""

from nodes.clean_text import clean_text


def test_html_to_text():
    body = "<html><style>p{}</style><p>Expected delivery:&nbsp;<b>By Fri 08 Jan 2027</b></p><p>Hi</p>"
    assert clean_text(body) == "Expected delivery: By Fri 08 Jan 2027\nHi"


def test_empty():
    assert clean_text(None) == ""
