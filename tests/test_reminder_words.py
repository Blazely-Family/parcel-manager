"""Tests for nodes/reminder_words.py. All shops and places are made up."""

from datetime import date

from nodes.reminder_words import build_request, check_line, plain_line

TODAY = date(2027, 1, 4)
ONE = [{"status": "ready_to_collect", "sender_name": None, "collect_place": "Sampletown Post Office",
        "collect_by": "2027-01-08"}]
TWO = [{"status": "ready_to_collect", "sender_name": "A"}, {"status": "ready_to_collect", "sender_name": "B"}]


def test_request_gives_the_facts():
    instructions, structure = build_request(ONE, TODAY)
    assert "Sampletown Post Office" in instructions and "by Friday 8 January" in instructions
    assert list(structure) == ["line"]
    assert build_request(ONE, TODAY)[0] != build_request(ONE, date(2027, 1, 5))[0]  # tone changes daily


def test_good_line_kept():
    line = "Don't forget, that parcel's still sitting at Sampletown Post Office, waiting for you by Friday 8 January."
    assert check_line({"line": line}, ONE, [], TODAY) == line


def test_line_missing_facts_or_saying_a_secret_is_dropped():
    assert check_line({"line": "A parcel is still waiting for you."}, ONE, [], TODAY) is None
    assert check_line({"line": "Your Example Shop parcel is still at Sampletown Post Office, by Friday 8 January."},
                      ONE, ["Example Shop"], TODAY) is None
    assert check_line({"line": "x" * 300}, ONE, [], TODAY) is None
    assert check_line(None, ONE, [], TODAY) is None


def test_many_parcels_need_the_count():
    assert check_line({"line": "Two parcels are still waiting at the post office."}, TWO, [], TODAY)
    assert check_line({"line": "Some parcels are still waiting."}, TWO, [], TODAY) is None


def test_plain_line():
    assert plain_line(ONE, TODAY) == (
        "There's still a parcel waiting to be picked up from Sampletown Post Office, by Friday 8 January."
    )
