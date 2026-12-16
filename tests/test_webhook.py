"""Tests du webhook : contrôle du jeton et aiguillage des notifications (actions mockées)."""

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from ops import webhook
from ops.config import load_settings

ALERT_FORM = {"notification_type": "PROBLEM", "host": "vm-web-01", "state": "DOWN", "project": "boulangerie-martin"}


@pytest.fixture
def webhook_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    """Client de test du webhook, configuré avec le jeton « jeton-de-test »."""
    monkeypatch.setenv("OPS_WEBHOOK_TOKEN", "jeton-de-test")
    load_settings.cache_clear()
    return TestClient(webhook.app)


@pytest.fixture
def fake_open_alert_task(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace l'action d'ouverture de tâche : aucun appel à OpenProject."""
    fake_action = MagicMock(return_value="tâche créée")
    monkeypatch.setattr(webhook, "open_alert_task", fake_action)
    return fake_action


def test_wrong_token_is_refused(webhook_client: TestClient, fake_open_alert_task: MagicMock) -> None:
    response = webhook_client.post("/alerts/icinga", data=ALERT_FORM, headers={"Authorization": "Bearer faux"})

    assert response.status_code == 401
    fake_open_alert_task.assert_not_called()


def test_webhook_without_configured_token_refuses_everything(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPS_WEBHOOK_TOKEN", "")
    load_settings.cache_clear()

    response = TestClient(webhook.app).post("/alerts/icinga", data=ALERT_FORM, headers={"Authorization": "Bearer "})

    assert response.status_code == 401


def test_problem_opens_the_alert_task(webhook_client: TestClient, fake_open_alert_task: MagicMock) -> None:
    response = webhook_client.post("/alerts/icinga", data=ALERT_FORM, headers={"Authorization": "Bearer jeton-de-test"})

    assert response.status_code == 200
    assert fake_open_alert_task.call_args.args[0].state_key == "vm-web-01!"


def test_other_notification_types_are_ignored(webhook_client: TestClient, fake_open_alert_task: MagicMock) -> None:
    form = ALERT_FORM | {"notification_type": "ACKNOWLEDGEMENT"}

    response = webhook_client.post("/alerts/icinga", data=form, headers={"Authorization": "Bearer jeton-de-test"})

    assert "ignorée" in response.json()["message"]
    fake_open_alert_task.assert_not_called()
