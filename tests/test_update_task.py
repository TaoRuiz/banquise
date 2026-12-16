"""Tests de l'action update_task (connecteur OpenProject mocké)."""

from unittest.mock import MagicMock

import pytest

from ops.actions.errors import ActionError
from ops.actions.write import update_task as update_task_module
from ops.actions.write.update_task import update_task
from tests.conftest import build_fake_client_context

NEW_STATUS = {"name": "Nouveau", "isClosed": False, "_links": {"self": {"href": "/statuses/1"}}}
IN_PROGRESS_STATUS = {"name": "En cours", "isClosed": False, "_links": {"self": {"href": "/statuses/7"}}}


def build_task(project_id: int = 7) -> dict:
    """Tâche OpenProject minimale au statut « Nouveau », dans le projet `project_id`."""
    return {
        "id": 46,
        "subject": "Corriger le formulaire de contact",
        "lockVersion": 2,
        "_links": {
            "self": {"href": "/api/v3/work_packages/46"},
            "project": {"href": f"/api/v3/projects/{project_id}"},
            "status": {"href": "/statuses/1"},
        },
    }


@pytest.fixture
def fake_openproject(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur OpenProject et la lecture du projet par des mocks."""
    fake_connector = MagicMock()
    fake_connector.build_client = build_fake_client_context()
    fake_connector.get_work_package.return_value = build_task()
    fake_connector.list_work_package_comments.return_value = []
    fake_connector.list_statuses.return_value = [NEW_STATUS, IN_PROGRESS_STATUS]
    fake_connector.find_user_by_login.return_value = {"_links": {"self": {"href": "/api/v3/users/5"}}}
    monkeypatch.setattr(update_task_module, "openproject", fake_connector)
    monkeypatch.setattr(update_task_module, "find_project", lambda identifier: {"id": 7, "name": "Fromagerie Dupont"})
    return fake_connector


def test_spent_hours_without_assignee_is_refused(fake_openproject: MagicMock) -> None:
    with pytest.raises(ActionError):
        update_task("fromagerie-dupont", 46, "fait", 1.5, None, None, dry_run=False)


def test_task_of_another_client_is_refused(fake_openproject: MagicMock) -> None:
    fake_openproject.get_work_package.return_value = build_task(project_id=99)

    with pytest.raises(ActionError):
        update_task("fromagerie-dupont", 46, "fait", None, None, None, dry_run=False)


def test_comment_already_present_writes_nothing(fake_openproject: MagicMock) -> None:
    fake_openproject.list_work_package_comments.return_value = ["fait"]

    report = update_task("fromagerie-dupont", 46, "fait\n", 1.5, "dev.demo", "En cours", dry_run=False)

    assert "rien à faire" in report
    fake_openproject.add_work_package_comment.assert_not_called()
    fake_openproject.create_time_entry.assert_not_called()
    fake_openproject.update_work_package.assert_not_called()


def test_comment_only_leaves_time_and_status_alone(fake_openproject: MagicMock) -> None:
    update_task("fromagerie-dupont", 46, "fait", None, None, None, dry_run=False)

    fake_openproject.add_work_package_comment.assert_called_once()
    fake_openproject.create_time_entry.assert_not_called()
    fake_openproject.update_work_package.assert_not_called()


def test_comment_time_and_status_are_written(fake_openproject: MagicMock) -> None:
    update_task("fromagerie-dupont", 46, "fait", 1.5, "dev.demo", "En cours", dry_run=False)

    assert fake_openproject.create_time_entry.call_args.args[1]["hours"] == "PT1H30M"
    status_change = fake_openproject.update_work_package.call_args.args[2]
    assert status_change["_links"]["status"]["href"] == "/statuses/7"


def test_unknown_status_lists_available_ones(fake_openproject: MagicMock) -> None:
    with pytest.raises(ActionError, match="En cours"):
        update_task("fromagerie-dupont", 46, "fait", None, None, "Terminé", dry_run=False)


def test_dry_run_writes_nothing(fake_openproject: MagicMock) -> None:
    update_task("fromagerie-dupont", 46, "fait", 1.5, "dev.demo", "En cours", dry_run=True)

    fake_openproject.add_work_package_comment.assert_not_called()
    fake_openproject.create_time_entry.assert_not_called()
    fake_openproject.update_work_package.assert_not_called()
