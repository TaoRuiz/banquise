"""Tests de la fiche client : construction (fonction pure), bandeau d'inactivité et supervision."""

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


def test_inactive_client_sheet_shows_a_banner() -> None:
    sheet = build_client_sheet([VIRTUAL_MACHINE], set(), None, inactive_since="2026-12-15")

    assert "**Client inactif depuis le 15/12/2026.**" in sheet


def test_disabled_host_is_not_shown_as_supervised(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_icinga = MagicMock()
    fake_icinga.build_director_client = build_fake_client_context()
    fake_icinga.find_host.return_value = {"object_name": "vm-web-01", "disabled": True}
    fake_openproject = MagicMock()
    monkeypatch.setattr(update_client_sheet_module, "icinga", fake_icinga)
    monkeypatch.setattr(update_client_sheet_module, "openproject", fake_openproject)
    monkeypatch.setattr(update_client_sheet_module, "find_project", lambda identifier: {"id": 7, "name": "Garage"})
    monkeypatch.setattr(update_client_sheet_module, "find_client_inventory", lambda identifier: (None, [VIRTUAL_MACHINE]))
    monkeypatch.setattr(update_client_sheet_module, "find_client_secrets_link", lambda name: None)

    update_client_sheet("garage-lambert", dry_run=False)

    written_sheet = fake_openproject.update_project_description.call_args.args[2]
    assert "non supervisé" in written_sheet
