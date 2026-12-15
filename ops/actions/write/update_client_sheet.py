"""Mise à jour de la fiche client : la description du projet OpenProject (ADR 0008)."""

from datetime import date

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_client_inventory import find_client_inventory
from ops.actions.read.find_client_secrets_link import find_client_secrets_link
from ops.actions.read.find_project import find_project
from ops.connectors import icinga, netbox, openproject


def build_client_sheet(
    virtual_machines: list[dict],
    supervised_host_names: set[str],
    secrets_link: str | None,
    inactive_since: str | None = None,
) -> str:
    """Construit le Markdown de la fiche client à partir de l'inventaire.

    La fiche est une vue calculée : serveurs du client dans NetBox, lien vers
    leur supervision Icinga s'ils sont supervisés, lien vers le dossier
    Passbolt. Aucun secret n'y figure, seulement des liens. `inactive_since`
    (date ISO, champ du tenant NetBox posé par le WF 4) ajoute un bandeau.
    """
    lines = [
        "## Fiche client",
        "",
        "_Tenue à jour automatiquement par ops : une modification à la main serait écrasée._",
        "",
    ]
    if inactive_since:
        lines += [f"**Client inactif depuis le {date.fromisoformat(inactive_since):%d/%m/%Y}.**", ""]
    lines += [
        "| Serveur | Application | Statut | Supervision |",
        "|---|---|---|---|",
    ]
    for virtual_machine in virtual_machines:
        vm_name = virtual_machine["name"]
        vm_link = netbox.build_public_link(f"/virtualization/virtual-machines/{virtual_machine['id']}/")
        application = virtual_machine["custom_fields"].get("application") or "—"
        status = virtual_machine["status"]["label"]
        supervision = (
            f"[état]({icinga.build_host_status_link(vm_name)})" if vm_name in supervised_host_names else "non supervisé"
        )
        lines.append(f"| [{vm_name}]({vm_link}) | {application} | {status} | {supervision} |")
    if not virtual_machines:
        lines.append("| aucun serveur inventorié | | | |")
    lines += ["", f"**Secrets** : {f'[dossier Passbolt]({secrets_link})' if secrets_link else 'aucun'}"]
    return "\n".join(lines)


def update_client_sheet(project_identifier: str, dry_run: bool) -> str:
    """Recalcule la fiche client et l'écrit dans la description du projet.

    Idempotent : si la fiche calculée est identique à la description
    actuelle, rien n'est écrit. Effet de bord (hors dry-run) : écriture dans
    OpenProject.
    """
    project = find_project(project_identifier)
    tenant, virtual_machines = find_client_inventory(project_identifier)

    with icinga.build_director_client() as director_client:
        # Un host désactivé (client inactif, WF 4) n'est plus supervisé.
        supervised_host_names = set()
        for virtual_machine in virtual_machines:
            host = icinga.find_host(director_client, virtual_machine["name"])
            if host is not None and not host.get("disabled"):
                supervised_host_names.add(virtual_machine["name"])
    inactive_since = tenant["custom_fields"].get("inactive_since") if tenant is not None else None
    client_sheet = build_client_sheet(
        virtual_machines, supervised_host_names, find_client_secrets_link(project["name"]), inactive_since
    )

    current_description = (project.get("description") or {}).get("raw") or ""
    if current_description.strip() == client_sheet.strip():
        return f"Fiche client de « {project['name']} » déjà à jour : rien à faire."

    if dry_run:
        announce_planned_write("openproject", f"remplacer la description du projet « {project['name']} » par :")
        print(client_sheet)
        return "Dry-run : aucune écriture."

    with openproject.build_client() as openproject_client:
        openproject.update_project_description(openproject_client, project["id"], client_sheet)
    return f"Fiche client de « {project['name']} » mise à jour ({len(virtual_machines)} serveur(s))."
