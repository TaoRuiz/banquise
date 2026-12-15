"""Tests de l'action store_secret (connecteur Passbolt mocké)."""

from unittest.mock import MagicMock

import pytest

from ops.actions.write import store_secret as store_secret_module
from ops.actions.write.store_secret import store_secret
from tests.conftest import build_fake_client_context


@pytest.fixture
def fake_passbolt(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur Passbolt et la lecture du projet par des mocks."""
    fake_connector = MagicMock()
    fake_connector.open_session = build_fake_client_context()
    fake_connector.build_folder_link.return_value = "http://passbolt/app/folders/view/1"
    monkeypatch.setattr(store_secret_module, "passbolt", fake_connector)
    monkeypatch.setattr(store_secret_module, "find_project", lambda identifier: {"name": "Boulangerie Martin"})
    return fake_connector


def test_existing_secret_is_not_created_again(fake_passbolt: MagicMock) -> None:
    fake_passbolt.find_folder_by_name.return_value = {"id": "folder-1"}
    fake_passbolt.list_resource_names_in_folder.return_value = ["SSH root vm-web-01"]

    report = store_secret("boulangerie-martin", "SSH root vm-web-01", "root", "ssh://vm", "secret", dry_run=False)

    assert "déjà présent" in report
    fake_passbolt.create_resource.assert_not_called()


def test_dry_run_writes_nothing(fake_passbolt: MagicMock) -> None:
    fake_passbolt.find_folder_by_name.return_value = None

    report = store_secret("boulangerie-martin", "SSH root vm-web-01", "root", "ssh://vm", "", dry_run=True)

    assert report == "Dry-run : aucune écriture."
    fake_passbolt.create_folder.assert_not_called()
    fake_passbolt.create_resource.assert_not_called()


def test_first_secret_creates_and_shares_folder_then_resource(fake_passbolt: MagicMock) -> None:
    fake_passbolt.find_folder_by_name.return_value = None
    fake_passbolt.create_folder.return_value = {"id": "folder-1"}
    fake_passbolt.find_user_with_public_key.return_value = {"id": "admin-1", "username": "admin@example.com"}
    fake_passbolt.create_resource.return_value = "resource-1"

    store_secret("boulangerie-martin", "SSH root vm-web-01", "root", "ssh://vm", "secret", dry_run=False)

    fake_passbolt.share_folder_with_user.assert_called_once()
    fake_passbolt.share_resource_with_user.assert_called_once()
