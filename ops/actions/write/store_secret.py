"""Stockage d'un mot de passe généré par Ansible dans le dossier Passbolt du client."""

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_project import find_project
from ops.config import load_settings
from ops.connectors import passbolt


def store_secret(
    project_identifier: str,
    secret_name: str,
    username: str,
    uri: str,
    password: str,
    dry_run: bool,
) -> str:
    """Range un mot de passe dans le dossier Passbolt du client et renvoie un compte rendu.

    Le dossier porte le nom du projet OpenProject ; il est créé au premier
    secret et partagé avec l'admin sys (PASSBOLT_SHARE_WITH_USERNAME), sinon
    seul le compte d'ops verrait les secrets. Chaque secret est aussi partagé
    avec lui, rechiffré pour sa clé.

    Idempotent : un secret du même nom déjà présent dans le dossier n'est ni
    recréé ni modifié. Effet de bord (hors dry-run) : écritures dans Passbolt.
    """
    project = find_project(project_identifier)
    folder_name = project["name"]

    with passbolt.open_session() as session:
        folder = passbolt.find_folder_by_name(session, folder_name)
        if folder is not None:
            passbolt.import_shared_metadata_private_key(session)
            if secret_name in passbolt.list_resource_names_in_folder(session, folder["id"]):
                return (
                    f"Secret « {secret_name} » déjà présent dans le dossier « {folder_name} » : rien à faire. "
                    f"{passbolt.build_folder_link(folder['id'])}"
                )

        if dry_run:
            if folder is None:
                announce_planned_write("passbolt", f"créer le dossier « {folder_name} » et le partager")
            announce_planned_write(
                "passbolt", f"créer le secret « {secret_name} » ({username} @ {uri}) dans « {folder_name} » et le partager"
            )
            return "Dry-run : aucune écriture."

        share_with_user = passbolt.find_user_with_public_key(session, load_settings().passbolt_share_with_username)
        if folder is None:
            folder = passbolt.create_folder(session, folder_name)
            passbolt.share_folder_with_user(session, folder["id"], share_with_user["id"])

        resource_id = passbolt.create_resource(session, secret_name, username, uri, password, folder["id"])
        passbolt.share_resource_with_user(session, resource_id, share_with_user, password)
        return (
            f"Secret « {secret_name} » créé dans le dossier « {folder_name} » et partagé avec "
            f"{share_with_user['username']}. {passbolt.build_folder_link(folder['id'])}"
        )
