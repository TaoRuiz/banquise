"""Tests de la construction de la fiche client (fonction pure, sans connecteur)."""

from ops.actions.write.update_client_sheet import build_client_sheet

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
