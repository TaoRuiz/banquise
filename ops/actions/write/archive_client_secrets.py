"""Archivage des secrets d'un client dans Passbolt (WF 4)."""

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_project import find_project
from ops.config import load_settings
from ops.connectors import passbolt

ARCHIVES_FOLDER_NAME = "Archives"


def archive_client_secrets(project_identifier: str, dry_run: bool) -> str:
    """Déplace le dossier Passbolt du client dans le dossier « Archives ».

    Les secrets sont gardés (rien n'est supprimé), mais rangés à part.
    « Archives » est créé au premier besoin et partagé avec le seul admin sys
    (PASSBOLT_SHARE_WITH_USERNAME) : c'est l'accès restreint (ADR 0021).
    Idempotent : un dossier déjà dans « Archives » n'est pas déplacé.
    Effet de bord (hors dry-run) : écritures dans Passbolt.
    """
    project = find_project(project_identifier)
    client_folder_name = project["name"]

    with passbolt.open_session() as session:
        client_folder = passbolt.find_folder_by_name(session, client_folder_name)
        if client_folder is None:
            return f"Aucun dossier Passbolt « {client_folder_name} » : rien à faire."
        archives_folder = passbolt.find_folder_by_name(session, ARCHIVES_FOLDER_NAME)
        if archives_folder is not None and client_folder["folder_parent_id"] == archives_folder["id"]:
            return (
                f"Dossier « {client_folder_name} » déjà dans « {ARCHIVES_FOLDER_NAME} » : rien à faire. "
                f"{passbolt.build_folder_link(client_folder['id'])}"
            )

        if dry_run:
            if archives_folder is None:
                announce_planned_write("passbolt", f"créer le dossier « {ARCHIVES_FOLDER_NAME} » et le partager")
            announce_planned_write(
                "passbolt", f"déplacer le dossier « {client_folder_name} » dans « {ARCHIVES_FOLDER_NAME} »"
            )
            return "Dry-run : aucune écriture."

        if archives_folder is None:
            share_with_user = passbolt.find_user_with_public_key(session, load_settings().passbolt_share_with_username)
            archives_folder = passbolt.create_folder(session, ARCHIVES_FOLDER_NAME)
            passbolt.share_folder_with_user(session, archives_folder["id"], share_with_user["id"])
        passbolt.move_folder(session, client_folder["id"], archives_folder["id"])
    return (
        f"Dossier « {client_folder_name} » déplacé dans « {ARCHIVES_FOLDER_NAME} ». "
        f"{passbolt.build_folder_link(client_folder['id'])}"
    )
