import pytest

from email_mcp.drafts import DraftError, is_address, load_contacts, make_draft

CONTACTS = {"γιωργοσ": "g@example.com"}


def draft(to="a@example.com", subject="Hi", body="Text", cc=""):
    return make_draft(to, subject, body, cc, CONTACTS)


@pytest.mark.parametrize("good", ["a@example.com", "first.last+tag@sub.example.co.uk"])
def test_valid_addresses(good):
    assert is_address(good)


@pytest.mark.parametrize(
    "bad",
    ["", "a", "a@b", "a b@example.com", "a@example.com\nbcc:x@y.com", "a@example.com?bcc=x@y.com", "a..b@example.com"],
)
def test_invalid_addresses(bad):
    assert not is_address(bad)


def test_contacts_file(tmp_path):
    path = tmp_path / "contacts.txt"
    path.write_text("# friends\nΓιώργος, Γιώργο = g@example.com\nbad = nope\n\nno separator\n", encoding="utf-8")
    assert load_contacts(path) == {"γιωργοσ": "g@example.com", "γιωργο": "g@example.com"}
    assert load_contacts(tmp_path / "missing.txt") == {}


def test_names_addresses_and_duplicates():
    assert draft("ΓΙΩΡΓΟΣ; b@example.com, g@example.com").to == ("g@example.com", "b@example.com")


@pytest.mark.parametrize("to", ["Γιώργ", "someone", "x@y"])
def test_unknown_recipients_are_never_guessed(to):
    with pytest.raises(DraftError, match="Ask the user"):
        draft(to)


@pytest.mark.parametrize(
    "fields",
    [
        {"to": " , "},
        {"subject": " "},
        {"body": "\n"},
        {"subject": "x" * 201},
        {"body": "x" * 10_001},
        {"to": ",".join(f"a{i}@example.com" for i in range(11))},
        {"cc": "nobody"},
    ],
)
def test_bad_drafts(fields):
    with pytest.raises(DraftError):
        draft(**fields)


def test_subject_stays_on_one_line_and_controls_are_removed():
    result = draft(subject="Hi\r\nBcc: x@y.com", body="a\r\nb\x00c")
    assert result.subject == "Hi Bcc: x@y.com" and result.body == "a\nbc"
