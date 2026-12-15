"""Tests de la fiche client : construction (fonction pure) et client pas encore inventorié."""

from unittest.mock import MagicMock

import pytest

from ops.actions.write import update_client_sheet as update_client_sheet_module
from ops.actions.write.update_client_sheet import build_client_sheet, update_client_sheet
from tests.conftest import build_fake_client_context

VIRTUAL_MACHINE = {
    "id": 3,
    "name": "vm-web-01",
    "status": {"label": "Active"},
    "custom_fields": {"application": "https://boulangerie-martin.fr"},
}


def test_sheet_links_servers_supervision_and_secrets() -> None:
    sheet = build_client_sheet([VIRTUAL_MACHINE], {"vm-web-01"}, "http://passbolt/app/folders/view/1")

    assert "[vm-web-01](" in sheet
    assert "https://boulangerie-martin.fr" in sheet
    assert "[état](" in sheet
    assert "[dossier Passbolt](http://passbolt/app/folders/view/1)" in sheet


def test_sheet_without_supervision_nor_secrets() -> None:
    sheet = build_client_sheet([VIRTUAL_MACHINE], set(), None)

    assert "non supervisé" in sheet
    assert "**Secrets** : aucun" in sheet


def test_sheet_without_any_server() -> None:
    assert "aucun serveur inventorié" in build_client_sheet([], set(), None)


def test_client_without_netbox_tenant_has_no_server(monkeypatch: pytest.MonkeyPatch) -> None:
    """NetBox refuse (400) un filtre sur un tenant inexistant : il ne doit pas être appelé."""
    fake_netbox = MagicMock()
    fake_netbox.build_client = build_fake_client_context()
    fake_netbox.find_first_object.return_value = None
    fake_icinga = MagicMock()
    fake_icinga.build_director_client = build_fake_client_context()
    monkeypatch.setattr(update_client_sheet_module, "netbox", fake_netbox)
    monkeypatch.setattr(update_client_sheet_module, "icinga", fake_icinga)
    monkeypatch.setattr(update_client_sheet_module, "find_project", lambda identifier: {"id": 7, "name": "Garage"})
    monkeypatch.setattr(update_client_sheet_module, "find_client_secrets_link", lambda name: None)

    update_client_sheet("garage-lambert", dry_run=True)

    fake_netbox.list_objects.assert_not_called()
