"""Tests du WF 3 : anti-doublon des tâches de panne et commentaire de retour à la normale.

Le fichier d'état est écrit dans un dossier temporaire de pytest ; le
connecteur OpenProject est mocké.
"""

from pathlib import Path
from unittest.mock import MagicMock

import pytest

from ops.actions.alert import IcingaAlert, load_open_alert_tasks, save_open_alert_tasks
from ops.actions.write import comment_alert_recovery as comment_alert_recovery_module
from ops.actions.write import open_alert_task as open_alert_task_module
from ops.actions.write.comment_alert_recovery import comment_alert_recovery
from ops.actions.write.open_alert_task import open_alert_task
from ops.config import load_settings
from tests.conftest import build_fake_client_context

DOWN_ALERT = IcingaAlert("vm-web-01", "", "DOWN", "CRITICAL - injoignable", "boulangerie-martin")
UP_ALERT = IcingaAlert("vm-web-01", "", "UP", "OK", "boulangerie-martin")


@pytest.fixture(autouse=True)
def alert_state_in_temporary_directory(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Fichier d'état dans un dossier temporaire (chemin absolu)."""
    monkeypatch.setenv("ALERT_STATE_FILE", str(tmp_path / "alert_tasks.json"))
    load_settings.cache_clear()


@pytest.fixture
def fake_openproject(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur OpenProject (et la lecture du projet) dans les deux actions."""
    fake_connector = MagicMock()
    fake_connector.build_client = build_fake_client_context()
    fake_connector.find_user_by_login.return_value = {"_links": {"self": {"href": "/api/v3/users/5"}}}
    fake_connector.list_project_types.return_value = [{"_links": {"self": {"href": "/types/1"}}}]
    fake_connector.create_work_package.return_value = {"id": 40}
    monkeypatch.setattr(open_alert_task_module, "openproject", fake_connector)
    monkeypatch.setattr(open_alert_task_module, "find_project", lambda identifier: {"id": 7, "name": "Boulangerie"})
    monkeypatch.setattr(comment_alert_recovery_module, "openproject", fake_connector)
    return fake_connector


def test_state_key_is_host_and_service() -> None:
    assert IcingaAlert("vm-web-01", "http", "CRITICAL", "", "p").state_key == "vm-web-01!http"


def test_first_problem_creates_a_task_and_remembers_it(fake_openproject: MagicMock) -> None:
    open_alert_task(DOWN_ALERT)

    fake_openproject.create_work_package.assert_called_once()
    assert load_open_alert_tasks() == {"vm-web-01!": 40}


def test_repeated_problem_creates_no_second_task(fake_openproject: MagicMock) -> None:
    open_alert_task(DOWN_ALERT)
    report = open_alert_task(DOWN_ALERT)

    assert "déjà suivie" in report
    fake_openproject.create_work_package.assert_called_once()


def test_recovery_comments_the_task_then_forgets_the_alert(fake_openproject: MagicMock) -> None:
    save_open_alert_tasks({"vm-web-01!": 40})

    comment_alert_recovery(UP_ALERT)

    assert fake_openproject.add_work_package_comment.call_args.args[1] == 40
    assert load_open_alert_tasks() == {}


def test_recovery_without_known_task_does_nothing(fake_openproject: MagicMock) -> None:
    report = comment_alert_recovery(UP_ALERT)

    assert "rien à faire" in report
    fake_openproject.add_work_package_comment.assert_not_called()
