"""Inscription dans NetBox d'une VM créée par le playbook, rattachée à son client."""

from ops.actions.dry_run import announce_planned_write
from ops.actions.errors import ActionError
from ops.actions.read.find_client_secrets_link import find_client_secrets_link
from ops.actions.read.find_project import find_project
from ops.config import load_settings
from ops.connectors import netbox

TENANTS_ENDPOINT = "/api/tenancy/tenants/"
CLUSTERS_ENDPOINT = "/api/virtualization/clusters/"
VIRTUAL_MACHINES_ENDPOINT = "/api/virtualization/virtual-machines/"


def create_vm(project_identifier: str, vm_name: str, application: str, dry_run: bool) -> str:
    """Inscrit la VM dans NetBox et renvoie un compte rendu.

    - Le client est un tenant NetBox, identifié par le slug du projet
      OpenProject ; il est créé s'il n'existe pas encore.
    - La VM est rangée dans le cluster NETBOX_CLUSTER, avec deux champs
      personnalisés : l'application hébergée et le lien vers le dossier
      Passbolt du client (jamais un secret).

    Idempotent : une VM du même nom, déjà rattachée à ce client, n'est ni
    recréée ni modifiée.
    Effet de bord (hors dry-run) : écritures dans NetBox.
    Lève `ActionError` si le nom de VM est déjà pris par un autre client, ou
    si le cluster configuré n'existe pas.
    """
    project = find_project(project_identifier)
    secrets_link = find_client_secrets_link(project["name"])

    with netbox.build_client() as client:
        existing_vm = netbox.find_first_object(client, VIRTUAL_MACHINES_ENDPOINT, {"name": vm_name})
        if existing_vm is not None:
            # Le nom de VM sert aussi de nom de host Icinga : il doit être
            # unique. Une VM homonyme chez un autre client n'est pas un
            # « rien à faire » mais une erreur de saisie à signaler.
            if not is_vm_of_client(existing_vm, project_identifier):
                raise ActionError(
                    f"Le nom « {vm_name} » est déjà pris dans NetBox par une VM d'un autre client "
                    f"({describe_vm_owner(existing_vm)}) : choisir un autre nom."
                )
            return (
                f"VM « {vm_name} » déjà présente dans NetBox : rien à faire. "
                f"{netbox.build_public_link(f'/virtualization/virtual-machines/{existing_vm["id"]}/')}"
            )

        cluster_name = load_settings().netbox_cluster
        cluster = netbox.find_first_object(client, CLUSTERS_ENDPOINT, {"name": cluster_name})
        if cluster is None:
            raise ActionError(f"Cluster NetBox « {cluster_name} » introuvable (voir NETBOX_CLUSTER et demo/seed.py).")

        tenant = netbox.find_first_object(client, TENANTS_ENDPOINT, {"slug": project_identifier})

        if dry_run:
            if tenant is None:
                announce_planned_write("netbox", f"créer le client (tenant) « {project['name']} »")
            announce_planned_write(
                "netbox",
                f"créer la VM « {vm_name} » dans « {cluster_name} », application {application}, "
                f"lien Passbolt : {secrets_link or 'aucun (dossier pas encore créé)'}",
            )
            return "Dry-run : aucune écriture."

        if tenant is None:
            tenant = netbox.create_object(
                client, TENANTS_ENDPOINT, {"name": project["name"], "slug": project_identifier}
            )

        created_vm = netbox.create_object(
            client,
            VIRTUAL_MACHINES_ENDPOINT,
            {
                "name": vm_name,
                "cluster": cluster["id"],
                "tenant": tenant["id"],
                "status": "active",
                "comments": "Inscrite automatiquement par ops à la fin du playbook.",
                "custom_fields": {"application": application, "passbolt_link": secrets_link},
            },
        )
        return (
            f"VM « {vm_name} » créée dans NetBox pour « {project['name']} ». "
            f"{netbox.build_public_link(f'/virtualization/virtual-machines/{created_vm["id"]}/')}"
        )


def is_vm_of_client(netbox_vm: dict, project_identifier: str) -> bool:
    """Indique si la VM NetBox est rattachée au client (tenant de même slug).

    Une VM sans tenant n'appartient à aucun client, donc pas à celui-ci.
    """
    tenant = netbox_vm.get("tenant")
    return tenant is not None and tenant["slug"] == project_identifier


def describe_vm_owner(netbox_vm: dict) -> str:
    """Renvoie le nom du client propriétaire de la VM, pour un message d'erreur."""
    tenant = netbox_vm.get("tenant")
    return f"client « {tenant['name']} »" if tenant is not None else "aucun client"
