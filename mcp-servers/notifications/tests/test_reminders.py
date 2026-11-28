import json
from datetime import datetime, timedelta

import pytest

from notifications_mcp import reminders
from notifications_mcp.reminders import ReminderError, ReminderStore, clean_message, fire_due, resolve_due

NOW = datetime(2026, 11, 28, 18, 0).astimezone()


@pytest.fixture
def store(tmp_path):
    return ReminderStore(tmp_path / "state" / "reminders.json")


def test_in_minutes():
    assert resolve_due(NOW, in_minutes=20) == NOW + timedelta(minutes=20)


def test_clock_time_today_and_tomorrow():
    assert resolve_due(NOW, at="18:30") == NOW + timedelta(minutes=30)
    assert resolve_due(NOW, at="09:00").replace(tzinfo=None) == datetime(2026, 11, 29, 9, 0)


def test_full_date():
    assert resolve_due(NOW, at="2026-12-01 10:15").replace(tzinfo=None) == datetime(2026, 12, 1, 10, 15)


@pytest.mark.parametrize(
    "kwargs",
    [
        {},
        {"in_minutes": -5},
        {"in_minutes": float("nan")},
        {"in_minutes": float("inf")},
        {"in_minutes": 10, "at": "18:30"},
        {"at": "25:99"},
        {"at": "tomorrow"},
        {"at": "2020-01-01 10:00"},
        {"at": "2099-01-01 10:00"},
    ],
)
def test_bad_times_are_refused(kwargs):
    with pytest.raises(ReminderError):
        resolve_due(NOW, **kwargs)


def test_message_is_cleaned_and_limited():
    assert clean_message("  a \n b ") == "a b"
    for bad in ("  ", "x" * 301):
        with pytest.raises(ReminderError):
            clean_message(bad)


def test_reminders_survive_a_restart(store):
    store.add("φαγητό", NOW)
    again = ReminderStore(store._path)
    assert [r.message for r in again.pending()] == ["φαγητό"]
    assert again.add("next", NOW).id == 2
    assert store._path.stat().st_mode & 0o077 == 0


def test_corrupt_file_is_kept_aside(store):
    store.add("a", NOW)
    store._path.write_text("{not json")
    assert ReminderStore(store._path).pending() == []
    assert store._path.with_suffix(".corrupt.json").read_text() == "{not json"


def test_pending_limit(store, monkeypatch):
    monkeypatch.setattr(reminders, "MAX_PENDING", 1)
    store.add("a", NOW)
    with pytest.raises(ReminderError):
        store.add("b", NOW)


def test_fires_once_and_only_when_due(store):
    shown = []
    store.add("now", NOW)
    store.add("later", NOW + timedelta(minutes=5))
    assert fire_due(store, lambda *a: shown.append(a), NOW) == 1
    assert fire_due(store, lambda *a: shown.append(a), NOW) == 0
    assert shown == [("Reminder", "now")]
    assert json.loads(store._path.read_text())["reminders"][0]["message"] == "later"


def test_missed_reminder_says_so(store):
    shown = []
    store.add("call", NOW - timedelta(hours=1))
    fire_due(store, lambda *a: shown.append(a), NOW)
    assert shown[0][0].startswith("Missed reminder")


def test_failed_notification_is_retried_then_dropped(store):
    def broken(*_args):
        raise RuntimeError("no desktop")

    store.add("a", NOW)
    now = NOW
    fire_due(store, broken, now)
    fire_due(store, broken, now)  # too early: waits before retrying
    assert store.pending()[0].attempts == 1
    for _ in range(reminders.MAX_ATTEMPTS - 1):
        now += timedelta(seconds=reminders.RETRY_SECONDS)
        fire_due(store, broken, now)
    assert store.pending() == []


def test_one_failure_does_not_block_the_others(store):
    shown = []

    def show(_title, message):
        if message == "bad":
            raise RuntimeError
        shown.append(message)

    store.add("bad", NOW)
    store.add("good", NOW)
    fire_due(store, show, NOW)
    assert shown == ["good"]
