"""Lecture des serveurs d'un client, pour les playbooks (ex. mise en inactivité, WF 4)."""

from ops.actions.read.find_client_inventory import find_client_inventory
from ops.actions.write.create_host import SHARED_HOSTING_TEMPLATE
from ops.connectors import icinga


def list_client_servers(project_identifier: str) -> list[dict]:
    """Renvoie les VM du client : nom, statut NetBox, application et mode d'hébergement.

    NetBox ne connaît pas le mode d'hébergement : il est déduit du template
    du host dans Director (« mutualise » → shared, sinon dedicated ; une VM
    non supervisée est considérée comme dédiée). Lecture seule.
    """
    _tenant, virtual_machines = find_client_inventory(project_identifier)
    servers = []
    with icinga.build_director_client() as director_client:
        for virtual_machine in virtual_machines:
            host = icinga.find_host(director_client, virtual_machine["name"])
            is_shared = host is not None and SHARED_HOSTING_TEMPLATE in (host.get("imports") or [])
            servers.append({
                "name": virtual_machine["name"],
                "status": virtual_machine["status"]["value"],
                "application": virtual_machine["custom_fields"].get("application") or "",
                "hosting_mode": "shared" if is_shared else "dedicated",
            })
    return servers
