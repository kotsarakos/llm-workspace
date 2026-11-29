import json
from datetime import datetime, timedelta

import pytest

from focus_mcp.peers import PeerError
from focus_mcp.sessions import (
    MAX_ATTEMPTS,
    RETRY,
    FocusError,
    SessionStore,
    check_minutes,
    clean_text,
    finish_due,
    new_session,
)

NOW = datetime(2026, 11, 29, 18, 0).astimezone()


class FakePeers:
    def __init__(self, notify_fails=False, pause_fails=False):
        self.notify_fails, self.pause_fails = notify_fails, pause_fails
        self.pauses, self.messages = 0, []

    def pause(self):
        self.pauses += 1
        if self.pause_fails:
            raise PeerError("down")

    def notify(self, message):
        if self.notify_fails:
            raise PeerError("down")
        self.messages.append(message)


@pytest.fixture
def path(tmp_path):
    return tmp_path / "state" / "focus.json"


def started(path, *, music=True, minutes=25, task="Report"):
    store = SessionStore(path)
    store.set(new_session(task, minutes, NOW, music))
    return store


@pytest.mark.parametrize("minutes", [0, 0.5, -5, 181, float("nan"), float("inf")])
def test_bad_minutes(minutes):
    with pytest.raises(FocusError):
        check_minutes(minutes)


def test_text_is_one_clean_line():
    assert clean_text("  a\n\tb\x00c\x1b  ", "task") == "a b c"
    with pytest.raises(FocusError, match="task is too long"):
        clean_text("x" * 101, "task")


def test_nothing_happens_before_the_end(path):
    peers = FakePeers()
    assert not finish_due(started(path), peers, NOW + timedelta(minutes=24, seconds=59))
    assert not peers.messages and not peers.pauses


def test_end_pauses_notifies_and_clears(path):
    store, peers = started(path), FakePeers()
    assert finish_due(store, peers, NOW + timedelta(minutes=25))
    assert peers.pauses == 1 and peers.messages == ["Focus session finished: Report. Time for a break."]
    assert store.get() is None and not path.exists()
    assert not finish_due(store, peers, NOW + timedelta(minutes=26))
    assert len(peers.messages) == 1


def test_music_that_was_not_started_is_not_paused(path):
    peers = FakePeers()
    finish_due(started(path, music=False), peers, NOW + timedelta(minutes=25))
    assert peers.pauses == 0 and peers.messages


def test_pause_failure_does_not_stop_the_notification(path):
    peers = FakePeers(pause_fails=True)
    assert finish_due(started(path), peers, NOW + timedelta(minutes=25))


def test_restart_keeps_the_session(path):
    started(path)
    again = SessionStore(path)
    assert again.get().task == "Report"
    assert path.stat().st_mode & 0o777 == 0o600


def test_missed_end_is_announced_and_music_left_alone(path):
    started(path)
    peers = FakePeers()
    assert finish_due(SessionStore(path), peers, NOW + timedelta(hours=3))
    assert peers.pauses == 0
    assert peers.messages == ["Focus session finished at 18:25: Report. Time for a break."]


def test_notification_is_retried_but_music_paused_once(path):
    store, peers = started(path), FakePeers(notify_fails=True)
    now = NOW + timedelta(minutes=25)
    assert not finish_due(store, peers, now)
    assert not finish_due(store, peers, now + timedelta(seconds=1))
    assert store.get().attempts == 1
    peers.notify_fails = False
    assert finish_due(store, peers, now + RETRY)
    assert peers.pauses == 1 and len(peers.messages) == 1


def test_gives_up_after_the_last_attempt(path):
    store, peers = started(path), FakePeers(notify_fails=True)
    now = NOW + timedelta(minutes=25)
    for i in range(MAX_ATTEMPTS):
        finish_due(store, peers, now + i * RETRY)
    assert store.get() is None


def test_only_the_same_session_is_taken(path):
    store = started(path)
    assert store.take("other") is None and store.get()
    assert store.take(store.get().id) and store.get() is None


@pytest.mark.parametrize(
    "text",
    ["", "[]", "{", '{"id": 1}', json.dumps({"id": "a", "task": "", "minutes": 1, "ends": "2026-11-29T18:00:00"})],
)
def test_unreadable_file_is_ignored(path, text):
    path.parent.mkdir(parents=True)
    path.write_text(text)
    assert SessionStore(path).get() is None
