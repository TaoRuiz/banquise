"""Tests de l'action create_vm (connecteur NetBox mocké)."""

from unittest.mock import MagicMock

import pytest

from ops.actions.errors import ActionError
from ops.actions.write import create_vm as create_vm_module
from ops.actions.write.create_vm import create_vm
from tests.conftest import build_fake_client_context


@pytest.fixture
def fake_netbox(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur NetBox, la lecture du projet et le lien Passbolt par des mocks."""
    fake_connector = MagicMock()
    fake_connector.build_client = build_fake_client_context()
    fake_connector.build_public_link.return_value = "http://netbox/vm"
    monkeypatch.setattr(create_vm_module, "netbox", fake_connector)
    monkeypatch.setattr(create_vm_module, "find_project", lambda identifier: {"name": "Boulangerie Martin"})
    monkeypatch.setattr(create_vm_module, "find_client_secrets_link", lambda client_name: "http://passbolt/folder")
    return fake_connector


def test_existing_vm_of_same_client_is_not_recreated(fake_netbox: MagicMock) -> None:
    fake_netbox.find_first_object.return_value = {
        "id": 7,
        "tenant": {"name": "Boulangerie Martin", "slug": "boulangerie-martin"},
    }

    report = create_vm("boulangerie-martin", "vm-web-01", "wordpress", False)

    assert "rien à faire" in report
    fake_netbox.create_object.assert_not_called()


def test_vm_name_taken_by_another_client_is_refused(fake_netbox: MagicMock) -> None:
    fake_netbox.find_first_object.return_value = {
        "id": 7,
        "tenant": {"name": "Fromagerie Dupont", "slug": "fromagerie-dupont"},
    }

    with pytest.raises(ActionError, match="Fromagerie Dupont"):
        create_vm("boulangerie-martin", "vm-web-01", "wordpress", False)

    fake_netbox.create_object.assert_not_called()


def test_vm_name_taken_by_vm_without_client_is_refused(fake_netbox: MagicMock) -> None:
    fake_netbox.find_first_object.return_value = {"id": 7, "tenant": None}

    with pytest.raises(ActionError, match="aucun client"):
        create_vm("boulangerie-martin", "vm-web-01", "wordpress", False)
