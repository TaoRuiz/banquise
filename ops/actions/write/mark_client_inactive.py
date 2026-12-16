"""Marquage d'un client comme inactif dans NetBox (WF 4)."""

from datetime import date

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_client_inventory import TENANTS_ENDPOINT, find_client_inventory
from ops.actions.read.find_project import find_project
from ops.actions.errors import ActionError
from ops.connectors import netbox


def mark_client_inactive(project_identifier: str, dry_run: bool) -> str:
    """Renseigne la date du jour dans le champ « Inactif depuis » du client (tenant NetBox).

    La fiche client lit ce champ pour afficher son bandeau : la date est donc
    une donnée de l'inventaire, pas un texte écrit à la main dans la fiche.
    Idempotent : une date déjà renseignée est conservée (c'est la date
    réelle de mise en inactivité, même si le playbook est rejoué plus tard).
    Effet de bord (hors dry-run) : écriture dans NetBox. Lève `ActionError`
    si le client n'a jamais été inventorié.
    """
    project = find_project(project_identifier)
    tenant, _virtual_machines = find_client_inventory(project_identifier)
    if tenant is None:
        raise ActionError(f"Client « {project['name']} » absent de NetBox : rien à marquer inactif.")

    inactive_since = tenant["custom_fields"].get("inactive_since")
    if inactive_since:
        return f"Client « {project['name']} » déjà inactif depuis le {inactive_since} : rien à faire."

    today = date.today().isoformat()
    if dry_run:
        announce_planned_write("netbox", f"marquer le client « {project['name']} » inactif depuis le {today}")
        return "Dry-run : aucune écriture."

    with netbox.build_client() as client:
        netbox.update_object(client, TENANTS_ENDPOINT, tenant["id"], {"custom_fields": {"inactive_since": today}})
    return f"Client « {project['name']} » marqué inactif depuis le {today} dans NetBox."
