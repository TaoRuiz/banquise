"""Passage des VM d'un client au statut « offline » dans NetBox (WF 4)."""

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_client_inventory import VIRTUAL_MACHINES_ENDPOINT, find_client_inventory
from ops.actions.read.find_project import find_project
from ops.connectors import netbox

OFFLINE_STATUS = "offline"


def set_client_vms_offline(project_identifier: str, dry_run: bool) -> str:
    """Passe toutes les VM du client en « offline », sans rien supprimer de l'inventaire.

    Idempotent : une VM déjà offline n'est pas modifiée.
    Effet de bord (hors dry-run) : écritures dans NetBox.
    """
    project = find_project(project_identifier)
    _tenant, virtual_machines = find_client_inventory(project_identifier)
    vms_to_switch_off = [vm for vm in virtual_machines if vm["status"]["value"] != OFFLINE_STATUS]
    if not vms_to_switch_off:
        return f"Aucune VM active pour « {project['name']} » dans NetBox : rien à faire."

    vm_names = ", ".join(vm["name"] for vm in vms_to_switch_off)
    if dry_run:
        announce_planned_write("netbox", f"passer en offline : {vm_names}")
        return "Dry-run : aucune écriture."

    with netbox.build_client() as client:
        for virtual_machine in vms_to_switch_off:
            netbox.update_object(client, VIRTUAL_MACHINES_ENDPOINT, virtual_machine["id"], {"status": OFFLINE_STATUS})
    return f"VM passées en offline dans NetBox : {vm_names}."
