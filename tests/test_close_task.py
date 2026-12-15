"""Tests de l'action close_task (connecteur OpenProject mocké)."""

from unittest.mock import MagicMock

import pytest

from ops.actions.errors import ActionError
from ops.actions.write import close_task as close_task_module
from ops.actions.write.close_task import close_task
from tests.conftest import build_fake_client_context

OPEN_STATUS = {"name": "Nouveau", "isClosed": False, "_links": {"self": {"href": "/statuses/1"}}}
CLOSED_STATUS = {"name": "Clôturé", "isClosed": True, "_links": {"self": {"href": "/statuses/12"}}}


def build_task(status_href: str, project_id: int = 7) -> dict:
    """Tâche OpenProject minimale, dans le projet `project_id`."""
    return {
        "id": 44,
        "subject": "Protéger le site",
        "lockVersion": 3,
        "_links": {
            "self": {"href": "/api/v3/work_packages/44"},
            "project": {"href": f"/api/v3/projects/{project_id}"},
            "status": {"href": status_href},
        },
    }


@pytest.fixture
def fake_openproject(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur OpenProject et la lecture du projet par des mocks."""
    fake_connector = MagicMock()
    fake_connector.build_client = build_fake_client_context()
    fake_connector.list_statuses.return_value = [OPEN_STATUS, CLOSED_STATUS]
    fake_connector.find_user_by_login.return_value = {"_links": {"self": {"href": "/api/v3/users/5"}}}
    monkeypatch.setattr(close_task_module, "openproject", fake_connector)
    monkeypatch.setattr(close_task_module, "find_project", lambda identifier: {"id": 7, "name": "Fromagerie Dupont"})
    return fake_connector


def test_task_of_another_client_is_refused(fake_openproject: MagicMock) -> None:
    fake_openproject.get_work_package.return_value = build_task("/statuses/1", project_id=99)

    with pytest.raises(ActionError):
        close_task("fromagerie-dupont", 44, "fait", 0.25, "admin.sys", dry_run=False)


def test_closed_task_is_left_untouched(fake_openproject: MagicMock) -> None:
    fake_openproject.get_work_package.return_value = build_task("/statuses/12")

    report = close_task("fromagerie-dupont", 44, "fait", 0.25, "admin.sys", dry_run=False)

    assert "rien à faire" in report
    fake_openproject.create_time_entry.assert_not_called()
    fake_openproject.update_work_package.assert_not_called()


def test_open_task_gets_comment_time_then_closed_status(fake_openproject: MagicMock) -> None:
    fake_openproject.get_work_package.return_value = build_task("/statuses/1")

    close_task("fromagerie-dupont", 44, "fait", 0.25, "admin.sys", dry_run=False)

    fake_openproject.add_work_package_comment.assert_called_once()
    assert fake_openproject.create_time_entry.call_args.args[1]["hours"] == "PT0H15M"
    status_change = fake_openproject.update_work_package.call_args.args[2]
    assert status_change["_links"]["status"]["href"] == "/statuses/12"
