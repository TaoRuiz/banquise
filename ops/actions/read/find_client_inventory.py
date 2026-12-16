"""Lecture de l'inventaire NetBox d'un client : son tenant et ses VM."""

from ops.connectors import netbox

TENANTS_ENDPOINT = "/api/tenancy/tenants/"
VIRTUAL_MACHINES_ENDPOINT = "/api/virtualization/virtual-machines/"


def find_client_inventory(project_identifier: str) -> tuple[dict | None, list[dict]]:
    """Renvoie le tenant NetBox du client (slug = identifiant du projet) et ses VM.

    Un client pas encore inventorié (aucun `ops vm create`) n'a pas de
    tenant : renvoie (None, []). On ne filtre jamais les VM sur un tenant
    inexistant, car NetBox répond alors 400.
    """
    with netbox.build_client() as client:
        tenant = netbox.find_first_object(client, TENANTS_ENDPOINT, {"slug": project_identifier})
        if tenant is None:
            return None, []
        virtual_machines = netbox.list_objects(client, VIRTUAL_MACHINES_ENDPOINT, {"tenant_id": str(tenant["id"])})
    return tenant, virtual_machines
