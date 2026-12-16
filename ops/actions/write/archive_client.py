"""Archivage du projet OpenProject d'un client (dernière étape du WF 4)."""

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_project import find_project
from ops.connectors import openproject


def archive_client(project_identifier: str, dry_run: bool) -> str:
    """Archive le projet OpenProject du client : lisible, mais plus modifiable.

    À appeler en dernier : une fois archivé, le projet n'accepte plus de
    tâche ni de modification de sa fiche.
    Idempotent : un projet déjà archivé n'est pas touché (OpenProject
    refuserait d'ailleurs un second archivage).
    Effet de bord (hors dry-run) : écriture dans OpenProject.
    """
    project = find_project(project_identifier)
    if not project["active"]:
        return f"Projet « {project['name']} » déjà archivé : rien à faire."

    if dry_run:
        announce_planned_write("openproject", f"archiver le projet « {project['name']} »")
        return "Dry-run : aucune écriture."

    with openproject.build_client() as client:
        openproject.archive_project(client, project["id"])
    return f"Projet « {project['name']} » archivé dans OpenProject."
