import logging
from datetime import datetime

import pytest

from notifications_mcp.notifier import NotifyError
from notifications_mcp.reminders import ReminderStore
from notifications_mcp.service import NotificationService

NOW = datetime(2026, 11, 28, 18, 0).astimezone()


@pytest.fixture
def shown():
    return []


@pytest.fixture
def service(tmp_path, shown):
    return NotificationService(ReminderStore(tmp_path / "r.json"), lambda *a: shown.append(a), now=lambda: NOW)


def test_notify(service, shown):
    assert service.notify("hi") == "Notification sent."
    assert shown == [("llm-workspace", "hi")]


def test_reminder_lifecycle(service, shown):
    assert service.set_reminder("food", in_minutes=20) == "Reminder set: #1 at 18:20 (in 20 min): food"
    assert service.list_reminders() == "#1 at 18:20 (in 20 min): food"
    assert service.cancel_reminder(1) == "Cancelled reminder #1: food"
    assert service.list_reminders() == "There are no pending reminders."
    assert shown == []


def test_errors_become_messages(service):
    assert service.set_reminder("food").startswith("Failed:")
    assert service.set_reminder("", in_minutes=1).startswith("Failed:")
    assert service.cancel_reminder(9).startswith("Failed: There is no reminder #9")
    assert service.list_reminders() == "There are no pending reminders."


def test_notifier_failure_is_reported(tmp_path):
    def broken(*_a):
        raise NotifyError("no desktop")

    service = NotificationService(ReminderStore(tmp_path / "r.json"), broken)
    assert service.notify("hi") == "Failed: no desktop"


def test_reminder_text_is_not_logged(service, caplog):
    with caplog.at_level(logging.INFO):
        service.set_reminder("private thing", in_minutes=5)
    assert "tool=set_reminder -> ok" in caplog.text
    assert "private thing" not in caplog.text
