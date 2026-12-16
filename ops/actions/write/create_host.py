"""Mise en supervision Icinga (via Director) d'une VM créée par le playbook."""

from enum import StrEnum

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_project import find_project
from ops.connectors import icinga


class VmType(StrEnum):
    """Rôle de la VM, qui détermine le template de supervision en hébergement dédié."""

    web = "web"
    bdd = "bdd"


class HostingMode(StrEnum):
    """Hébergement dédié (une VM par client) ou mutualisé (serveur partagé)."""

    dedicated = "dedicated"
    shared = "shared"


SHARED_HOSTING_TEMPLATE = "mutualise"


def choose_host_template(vm_type: VmType, hosting_mode: HostingMode) -> str:
    """Renvoie le template Director : « mutualise » en mutualisé, sinon le type de VM."""
    if hosting_mode == HostingMode.shared:
        return SHARED_HOSTING_TEMPLATE
    return vm_type.value


def create_host(
    project_identifier: str,
    host_name: str,
    address: str,
    vm_type: VmType,
    hosting_mode: HostingMode,
    dry_run: bool,
) -> str:
    """Crée le host dans Director, déploie la configuration et renvoie un compte rendu.

    Le host importe le template choisi (contrôles, nombre d'essais avant
    alerte) et porte en variables le client : le webhook d'alerte (WF 3) s'en
    sert pour créer la tâche dans le bon projet OpenProject.

    Idempotent : un host du même nom n'est ni recréé ni modifié, et rien
    n'est redéployé. Effet de bord (hors dry-run) : écriture dans Director et
    rechargement d'Icinga 2.
    """
    project = find_project(project_identifier)
    template = choose_host_template(vm_type, hosting_mode)

    with icinga.build_director_client() as client:
        if icinga.find_host(client, host_name) is not None:
            return (
                f"Host « {host_name} » déjà supervisé : rien à faire. {icinga.build_host_status_link(host_name)}"
            )

        if dry_run:
            announce_planned_write(
                "icinga", f"créer le host « {host_name} » ({address}) avec le template « {template} », puis déployer"
            )
            return "Dry-run : aucune écriture."

        icinga.create_host(
            client,
            {
                "object_name": host_name,
                "object_type": "object",
                "imports": [template],
                "address": address,
                "vars": {
                    "openproject_project": project_identifier,
                    "client_name": project["name"],
                },
            },
        )
        icinga.deploy_configuration(client)
    return (
        f"Host « {host_name} » supervisé (template « {template} ») et configuration déployée. "
        f"{icinga.build_host_status_link(host_name)}"
    )
