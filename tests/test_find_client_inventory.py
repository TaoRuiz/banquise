"""Tests de la lecture de l'inventaire NetBox d'un client (connecteur mocké)."""

from unittest.mock import MagicMock

import pytest

from ops.actions.read import find_client_inventory as find_client_inventory_module
from ops.actions.read.find_client_inventory import find_client_inventory
from tests.conftest import build_fake_client_context


@pytest.fixture
def fake_netbox(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur NetBox par un mock."""
    fake_connector = MagicMock()
    fake_connector.build_client = build_fake_client_context()
    monkeypatch.setattr(find_client_inventory_module, "netbox", fake_connector)
    return fake_connector


def test_client_without_tenant_has_no_server(fake_netbox: MagicMock) -> None:
    """NetBox refuse (400) un filtre sur un tenant inexistant : il ne doit pas être appelé."""
    fake_netbox.find_first_object.return_value = None

    assert find_client_inventory("garage-lambert") == (None, [])
    fake_netbox.list_objects.assert_not_called()


def test_client_virtual_machines_are_filtered_by_tenant_id(fake_netbox: MagicMock) -> None:
    fake_netbox.find_first_object.return_value = {"id": 4}
    fake_netbox.list_objects.return_value = [{"name": "vm-web-gl01"}]

    tenant, virtual_machines = find_client_inventory("garage-lambert")

    assert virtual_machines == [{"name": "vm-web-gl01"}]
    assert fake_netbox.list_objects.call_args.args[2] == {"tenant_id": "4"}
