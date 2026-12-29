"""Tests for nodes/recipient.py, nodes/recipient_mark.py, nodes/marks.py and
how "who it's for" is shown (answer, surprise mask). All names are made up."""

from datetime import date

from nodes.answer import spoken_answer
from nodes.ledger import apply_notice
from nodes.marks import MARKED, NOTHING, WAITING, WHICH_ONE, apply_marks
from nodes.notice import ON_THE_WAY, Email, Notice
from nodes.recipient import parse_people, recipient
from nodes.recipient_mark import mark_for
from nodes.recipient_reply import recipient_reply
from nodes.surprise import is_surprise_mark, mark, mask, without_surprises
from nodes.surprise_reply import surprise_reply

TODAY = date(2027, 1, 4)
PEOPLE = parse_people(
    "Sam: sam@example.com, Samuel\nAlex: alex@example.com\n\nnot a person line"
)


def email(text="", subject="Your order is on the way", to=()):
    return Email(sender="shop@example.com", subject=subject, text=text, received=TODAY, to=tuple(to))


def notice(shop="Example Shop", tracking="33TEST0001234", who=None):
    return Notice(carrier="Shop", kind=ON_THE_WAY, sender_name=shop, tracking=tracking,
                  by_date=None, received=TODAY, recipient=who)


def test_people_list_reads_names_addresses_and_other_names():
    sam = next(p for p in PEOPLE if p.name == "Sam")
    assert sam.addresses == ("sam@example.com",) and "samuel" in sam.names
    assert [p.name for p in PEOPLE] == ["Sam", "Alex", "not a person line"]


def test_first_address_wins_and_plus_tags_are_ignored():
    assert recipient(email(to=["parcels@example.org", "Sam+shop@Example.com"]), PEOPLE) == "Sam"


def test_shared_mailbox_is_unknown_not_guessed():
    assert recipient(email(to=["family@example.com"], text="Thanks for your order!"), PEOPLE) is None


def test_hand_forward_uses_the_forwarded_to_line():
    text = "---------- Forwarded message ---------\nFrom: Shop <shop@example.com>\nTo: <alex@example.com>\n"
    assert recipient(email(to=["parcels@example.org"], text=text), PEOPLE) == "Alex"


def test_greeting_names_the_person():
    assert recipient(email(text="Hi Samuel, your order is on the way."), PEOPLE) == "Sam"


def test_delivery_name_beats_mailbox_and_greeting():
    text = "Hi Sam, thanks for your order.\nShipping address:\nAlex Example\n1 Example St"
    assert recipient(email(to=["sam@example.com"], text=text), PEOPLE) == "Alex"
    assert recipient(email(text="Delivering to: Alex, Example St"), PEOPLE) == "Alex"


def test_courier_subject_names_the_recipient():
    subject = "Courier notification - Alex Example SUBURB/AB123/OUT"
    assert recipient(email(subject=subject, to=["sam@example.com"]), PEOPLE) == "Alex"


def test_delivery_label_with_no_listed_name_falls_back_to_mailbox():
    text = "Delivering to: SUBURB 7000"
    assert recipient(email(to=["sam@example.com"], text=text), PEOPLE) == "Sam"


def test_two_people_fit_means_unknown():
    assert recipient(email(to=["sam@example.com", "alex@example.com"]), PEOPLE) is None
    assert recipient(email(text="Hi there"), PEOPLE) is None
    assert recipient(email(to=["sam@example.com"]), []) is None


def test_email_recipient_never_beats_what_a_person_said():
    parcels = apply_notice({}, notice(who="Sam"), TODAY)
    (key,) = parcels
    assert parcels[key]["for"] == "Sam" and parcels[key]["for_source"] == "email"
    parcels, _, result, _ = mark_for(parcels, [], "Example Shop", None, None, "Alex", TODAY)
    assert result == MARKED and parcels[key]["for"] == "Alex"
    parcels = apply_notice(parcels, notice(who="Sam"), TODAY)
    assert parcels[key]["for"] == "Alex" and parcels[key]["for_source"] == "told"


def test_mark_for_waits_for_the_next_parcel_and_needs_a_name():
    parcels, marks, result, _ = mark_for({}, [], "Example Shop", None, None, "Sam", TODAY)
    assert result == WAITING and len(marks) == 1 and not is_surprise_mark(marks[0])
    parcels, marks = apply_marks(apply_notice({}, notice(), TODAY), marks, TODAY)
    assert marks == [] and next(iter(parcels.values()))["for"] == "Sam"
    assert mark_for({}, [], "Example Shop", None, None, " ", TODAY)[2] == NOTHING
    assert mark_for({}, [], None, None, None, "Sam", TODAY)[2] == NOTHING


def test_two_from_one_shop_asks_which():
    parcels = apply_notice(apply_notice({}, notice(), TODAY), notice(tracking="33TEST0005678"), TODAY)
    _, _, result, fits = mark_for(parcels, [], "Example Shop", None, None, "Sam", TODAY)
    assert result == WHICH_ONE and fits == 2
    assert recipient_reply(result, "Example Shop", "Sam", fits).endswith("?")


def test_answer_says_for_or_addressed_to():
    told = {"status": "coming_today", "sender_name": "Example Shop", "for": "Sam", "for_source": "told"}
    guessed = {"status": "coming_today", "sender_name": "Other Shop", "for": "Alex", "for_source": "email"}
    text = spoken_answer([told, guessed], TODAY)
    assert "a parcel for Sam from Example Shop" in text
    assert "a parcel addressed to Alex from Other Shop" in text


def test_surprise_for_someone_hides_who_its_for():
    parcels = apply_notice({}, notice(), TODAY)
    parcels, marks, result, _ = mark(parcels, [], "Example Shop", None, TODAY, for_person="Sam")
    (p,) = parcels.values()
    assert result == MARKED and p["surprise"] and p["for"] == "Sam"
    shown = mask(p)
    assert shown["for"] is None and shown["sender_name"] is None
    assert spoken_answer([{**shown, "status": "coming_today"}], TODAY) == "Coming today: a parcel."
    assert "surprise for Sam" in surprise_reply(result, "Example Shop", 1, "Sam")


def test_clear_surprises_keeps_who_its_for():
    _, marks, _, _ = mark({}, [], "Example Shop", None, TODAY, for_person="Sam")
    _, marks2, _, _ = mark({}, marks, "Other Shop", None, TODAY)
    left = without_surprises(marks2)
    assert len(left) == 1 and left[0]["set"] == {"for": "Sam", "for_source": "told"}


def test_old_marks_without_set_are_surprises():
    old = [{"shop": "Example Shop", "tracking_end": "", "item": None, "made_on": TODAY.isoformat()}]
    parcels, marks = apply_marks(apply_notice({}, notice(), TODAY), old, TODAY)
    assert marks == [] and next(iter(parcels.values()))["surprise"]
