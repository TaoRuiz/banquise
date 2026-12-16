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

    Idempotent : une VM du même nom n'est ni recréée ni modifiée.
    Effet de bord (hors dry-run) : écritures dans NetBox.
    Lève `ActionError` si le cluster configuré n'existe pas.
    """
    project = find_project(project_identifier)
    secrets_link = find_client_secrets_link(project["name"])

    with netbox.build_client() as client:
        existing_vm = netbox.find_first_object(client, VIRTUAL_MACHINES_ENDPOINT, {"name": vm_name})
        if existing_vm is not None:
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
