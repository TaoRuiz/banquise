"""Tests de l'action create_task (connecteur OpenProject mocké)."""

from unittest.mock import MagicMock

import pytest

from ops.actions.write import create_task as create_task_module
from ops.actions.write.create_task import create_task, format_hours_as_iso_duration
from tests.conftest import build_fake_client_context

PROJECT = {"id": 7, "name": "Boulangerie Martin", "identifier": "boulangerie-martin", "active": True}


@pytest.fixture
def fake_openproject(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur OpenProject et la lecture du projet par des mocks."""
    fake_connector = MagicMock()
    fake_connector.build_client = build_fake_client_context()
    fake_connector.build_work_package_link.return_value = "http://openproject/work_packages/1"
    fake_connector.find_user_by_login.return_value = {"_links": {"self": {"href": "/api/v3/users/5"}}}
    fake_connector.list_project_types.return_value = [{"name": "Tâche", "_links": {"self": {"href": "/types/1"}}}]
    fake_connector.list_statuses.return_value = [
        {"name": "Nouveau", "isClosed": False, "_links": {"self": {"href": "/statuses/1"}}},
        {"name": "Clôturé", "isClosed": True, "_links": {"self": {"href": "/statuses/12"}}},
    ]
    monkeypatch.setattr(create_task_module, "openproject", fake_connector)
    monkeypatch.setattr(create_task_module, "find_project", lambda identifier: PROJECT)
    return fake_connector


@pytest.mark.parametrize(("hours", "expected_duration"), [(1.5, "PT1H30M"), (0.25, "PT0H15M"), (2, "PT2H0M")])
def test_format_hours_as_iso_duration(hours: float, expected_duration: str) -> None:
    assert format_hours_as_iso_duration(hours) == expected_duration


def test_existing_task_is_not_created_again(fake_openproject: MagicMock) -> None:
    fake_openproject.find_work_package_by_subject.return_value = {"id": 1}

    report = create_task("boulangerie-martin", "Mise en service", "récap", 0.5, "admin.sys", dry_run=False)

    assert "déjà présente" in report
    fake_openproject.create_work_package.assert_not_called()
    fake_openproject.create_time_entry.assert_not_called()


def test_archived_project_gets_no_task(fake_openproject: MagicMock, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(create_task_module, "find_project", lambda identifier: PROJECT | {"active": False})

    report = create_task("boulangerie-martin", "Mise en inactivité", "récap", 0.25, "admin.sys", dry_run=False)

    assert "archivé" in report
    fake_openproject.find_work_package_by_subject.assert_not_called()
    fake_openproject.create_work_package.assert_not_called()


def test_dry_run_writes_nothing(fake_openproject: MagicMock) -> None:
    fake_openproject.find_work_package_by_subject.return_value = None

    report = create_task("boulangerie-martin", "Mise en service", "récap", 0.5, "admin.sys", dry_run=True)

    assert report == "Dry-run : aucune écriture."
    fake_openproject.create_work_package.assert_not_called()
    fake_openproject.create_time_entry.assert_not_called()


def test_task_is_created_closed_with_its_time_entry(fake_openproject: MagicMock) -> None:
    fake_openproject.find_work_package_by_subject.return_value = None
    fake_openproject.create_work_package.return_value = {"id": 1, "_links": {"self": {"href": "/work_packages/1"}}}

    create_task("boulangerie-martin", "Mise en service", "récap", 1.5, "admin.sys", dry_run=False)

    work_package_payload = fake_openproject.create_work_package.call_args.args[2]
    assert work_package_payload["_links"]["status"]["href"] == "/statuses/12"
    time_entry_payload = fake_openproject.create_time_entry.call_args.args[1]
    assert time_entry_payload["hours"] == "PT1H30M"
    assert time_entry_payload["_links"]["entity"]["href"] == "/work_packages/1"
