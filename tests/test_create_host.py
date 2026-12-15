"""Tests de l'action create_host (connecteur Icinga mocké)."""

from unittest.mock import MagicMock

import pytest

from ops.actions.write import create_host as create_host_module
from ops.actions.write.create_host import HostingMode, VmType, choose_host_template, create_host
from tests.conftest import build_fake_client_context


@pytest.fixture
def fake_icinga(monkeypatch: pytest.MonkeyPatch) -> MagicMock:
    """Remplace le connecteur Icinga et la lecture du projet par des mocks."""
    fake_connector = MagicMock()
    fake_connector.build_director_client = build_fake_client_context()
    fake_connector.build_host_status_link.return_value = "http://icinga/host"
    monkeypatch.setattr(create_host_module, "icinga", fake_connector)
    monkeypatch.setattr(create_host_module, "find_project", lambda identifier: {"name": "Boulangerie Martin"})
    return fake_connector


@pytest.mark.parametrize(
    ("vm_type", "hosting_mode", "expected_template"),
    [
        (VmType.web, HostingMode.dedicated, "web"),
        (VmType.bdd, HostingMode.dedicated, "bdd"),
        (VmType.web, HostingMode.shared, "mutualise"),
        (VmType.bdd, HostingMode.shared, "mutualise"),
    ],
)
def test_choose_host_template(vm_type: VmType, hosting_mode: HostingMode, expected_template: str) -> None:
    assert choose_host_template(vm_type, hosting_mode) == expected_template


def test_existing_host_is_neither_created_nor_deployed(fake_icinga: MagicMock) -> None:
    fake_icinga.find_host.return_value = {"object_name": "vm-web-01"}

    report = create_host("boulangerie-martin", "vm-web-01", "10.0.0.1", VmType.web, HostingMode.dedicated, False)

    assert "déjà supervisé" in report
    fake_icinga.create_host.assert_not_called()
    fake_icinga.deploy_configuration.assert_not_called()


def test_new_host_carries_client_vars_then_is_deployed(fake_icinga: MagicMock) -> None:
    fake_icinga.find_host.return_value = None

    create_host("boulangerie-martin", "vm-web-01", "10.0.0.1", VmType.web, HostingMode.shared, False)

    host_payload = fake_icinga.create_host.call_args.args[1]
    assert host_payload["imports"] == ["mutualise"]
    assert host_payload["vars"]["openproject_project"] == "boulangerie-martin"
    fake_icinga.deploy_configuration.assert_called_once()
