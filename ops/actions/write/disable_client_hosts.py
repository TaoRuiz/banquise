"""Désactivation de la supervision des hosts d'un client dans Icinga Director (WF 4)."""

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_client_inventory import find_client_inventory
from ops.actions.read.find_project import find_project
from ops.connectors import icinga


def disable_client_hosts(project_identifier: str, dry_run: bool) -> str:
    """Désactive les hosts des VM du client, puis déploie la configuration.

    Indispensable avant d'éteindre les VM pour de bon : un host encore
    supervisé passerait DOWN, et le WF 3 ouvrirait une tâche de panne. Le
    host est désactivé, pas supprimé : il reste dans Director.
    Idempotent : un host déjà désactivé (ou absent) est ignoré, et rien n'est
    déployé s'il n'y a aucun changement.
    Effet de bord (hors dry-run) : écritures dans Director, puis déploiement.
    """
    project = find_project(project_identifier)
    _tenant, virtual_machines = find_client_inventory(project_identifier)

    with icinga.build_director_client() as client:
        hosts_to_disable = []
        for virtual_machine in virtual_machines:
            host = icinga.find_host(client, virtual_machine["name"])
            if host is not None and not host.get("disabled"):
                hosts_to_disable.append(virtual_machine["name"])
        if not hosts_to_disable:
            return f"Aucun host supervisé pour « {project['name']} » : rien à faire."

        host_names = ", ".join(hosts_to_disable)
        if dry_run:
            announce_planned_write("icinga", f"désactiver la supervision de {host_names}, puis déployer")
            return "Dry-run : aucune écriture."

        for host_name in hosts_to_disable:
            icinga.disable_host(client, host_name)
        icinga.deploy_configuration(client)
    return f"Supervision désactivée et configuration déployée : {host_names}."
