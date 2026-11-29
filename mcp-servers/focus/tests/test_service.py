import json
import logging
from datetime import datetime, timedelta

import pytest

from focus_mcp.peers import PeerError
from focus_mcp.service import SESSION_KEY, FocusService
from focus_mcp.sessions import SessionStore

NOW = datetime(2026, 11, 29, 18, 0).astimezone()


class FakePeers:
    def __init__(self):
        self.played, self.pauses = [], 0
        self.play_answer, self.notifications_up, self.pause_fails = "Playing Lofi on My-PC.", True, False

    def play(self, music):
        self.played.append(music)
        if isinstance(self.play_answer, Exception):
            raise self.play_answer
        return self.play_answer

    def pause(self):
        self.pauses += 1
        if self.pause_fails:
            raise PeerError("down")

    def can_notify(self):
        return self.notifications_up


class Clock:
    now = NOW

    def __call__(self):
        return self.now


@pytest.fixture
def peers():
    return FakePeers()


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def service(tmp_path, peers, clock):
    store = SessionStore(tmp_path / "focus.json")
    return FocusService(store, peers, default_minutes=25, default_music="lofi beats", now=clock)


def text(result):
    return result.content[0].text


def meta(result):
    return result.model_dump(mode="json", by_alias=True, exclude_none=True).get("_meta", {}).get(SESSION_KEY)


def test_defaults(service, peers):
    result = service.start()
    assert "25 minutes, until 18:25" in text(result) and peers.played == ["lofi beats"]
    assert meta(result)["minutes"] == 25 and meta(result)["endsAt"] == int(NOW.timestamp() * 1000) + 25 * 60_000


def test_own_choices(service, peers):
    result = service.start(50, "jazz", "Write\nreport")
    assert peers.played == ["jazz"] and meta(result)["task"] == "Write report"
    assert "Task: Write report." in service.status()


@pytest.mark.parametrize("music", ["none", "None", " off "])
def test_silence(service, peers, music):
    assert "No music." in text(service.start(music=music))
    assert peers.played == []
    service.stop()
    assert peers.pauses == 0


def test_missing_servers_are_reported_but_do_not_block(service, peers):
    peers.play_answer, peers.notifications_up = PeerError("the server is not responding"), False
    answer = text(service.start())
    assert "started" in answer and "Music could not start" in answer and "may not be announced" in answer


def test_music_the_user_must_start_is_never_paused(service, peers):
    peers.play_answer = "Opened a Spotify search for 'lofi beats'. Pick a result in the app to play it."
    service.start()
    service.stop()
    assert peers.pauses == 0


def test_one_session_at_a_time(service, peers):
    first = meta(service.start())
    second = service.start(10, "rock")
    assert second.is_error and "until 18:25" in text(second) and peers.played == ["lofi beats"]
    assert json.loads(service.state())["id"] == first["id"]


@pytest.mark.parametrize("kwargs", [{"minutes": 500}, {"minutes": -1}, {"minutes": float("nan")}, {"task": "x" * 200}])
def test_bad_input_changes_nothing(service, peers, kwargs):
    result = service.start(**kwargs)
    assert result.is_error and meta(result) is None
    assert peers.played == [] and service.state() == "{}"


def test_failure_does_not_leave_it_locked(service):
    service.start(minutes=500)
    assert not service.start().is_error


def test_status_counts_down(service, clock):
    assert service.status() == "No focus session is running."
    service.start()
    clock.now = NOW + timedelta(minutes=10, seconds=30)
    assert "15 minutes left" in service.status()
    clock.now = NOW + timedelta(minutes=24, seconds=30)
    assert "30 seconds left" in service.status()
    clock.now = NOW + timedelta(minutes=25)
    assert service.status() == "No focus session is running." and service.state() == "{}"


def test_stop_pauses_once(service, peers):
    service.start()
    assert service.stop() == "Focus session stopped."
    assert service.stop() == "No focus session is running."
    assert peers.pauses == 1


def test_stop_reports_a_music_problem(service, peers):
    service.start()
    peers.pause_fails = True
    assert "could not be paused" in service.stop() and service.state() == "{}"


def test_old_card_cannot_stop_a_newer_session(service):
    old = meta(service.start())["id"]
    service.stop()
    service.start()
    assert service.stop(old) == "No focus session is running." and service.state() != "{}"


def test_task_is_not_logged(service, caplog):
    with caplog.at_level(logging.INFO):
        service.start(task="Private thing")
    assert "tool=start_focus -> ok" in caplog.text and "Private" not in caplog.text
