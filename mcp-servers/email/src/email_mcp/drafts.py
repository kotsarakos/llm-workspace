"""Drafts: checking the fields and looking up contacts. No MCP here."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from pathlib import Path

MAX_RECIPIENTS = 10
MAX_SUBJECT = 200
MAX_BODY = 10_000

_ADDRESS = re.compile(r"[A-Za-z0-9._%+-]{1,64}@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,63}")


class DraftError(ValueError):
    """The draft cannot be prepared; the text is shown to the model."""


@dataclass(frozen=True)
class Draft:
    to: tuple[str, ...]
    cc: tuple[str, ...]
    subject: str
    body: str


def _fold(text: str) -> str:
    plain = "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c))
    return " ".join(plain.replace("ς", "σ").split())


def is_address(text: str) -> bool:
    return len(text) <= 254 and _ADDRESS.fullmatch(text) is not None and ".." not in text


def load_contacts(path: Path) -> dict[str, str]:
    """Read lines such as 'George, Giorgos = george@example.com'. Lines with a bad address are ignored."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return {}
    contacts: dict[str, str] = {}
    for line in lines:
        names, sep, address = line.partition("=")
        if line.lstrip().startswith("#") or not sep or not is_address(address.strip()):
            continue
        for name in names.split(","):
            if _fold(name):
                contacts[_fold(name)] = address.strip()
    return contacts


def resolve(recipients: str, contacts: dict[str, str]) -> tuple[str, ...]:
    """Turn 'George, maria@example.com' into addresses. Names must match a contact exactly: never guessed."""
    found: list[str] = []
    for item in (part.strip() for part in re.split(r"[,;]", recipients)):
        if not item:
            continue
        address = item if is_address(item) else contacts.get(_fold(item))
        if address is None:
            problem = "is not a valid address" if "@" in item else "is not in the contacts"
            raise DraftError(f"'{item[:60]}' {problem}. Ask the user for the email address.")
        if address.lower() not in (a.lower() for a in found):
            found.append(address)
    if len(found) > MAX_RECIPIENTS:
        raise DraftError(f"Too many recipients (max {MAX_RECIPIENTS}).")
    return tuple(found)


def make_draft(to: str, subject: str, body: str, cc: str, contacts: dict[str, str]) -> Draft:
    recipients = resolve(to, contacts)
    if not recipients:
        raise DraftError("Who is it for? Ask the user for the email address.")
    subject = " ".join(subject.split())  # one line
    body = "".join(c for c in body.replace("\r\n", "\n") if c in "\n\t" or unicodedata.category(c) != "Cc").strip()
    if not subject or not body:
        raise DraftError("The subject and the body cannot be empty.")
    if len(subject) > MAX_SUBJECT or len(body) > MAX_BODY:
        raise DraftError(f"Too long: subject up to {MAX_SUBJECT} and body up to {MAX_BODY} characters.")
    return Draft(recipients, resolve(cc, contacts), subject, body)
