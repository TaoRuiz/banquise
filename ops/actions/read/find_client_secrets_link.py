"""Lecture du lien vers le dossier Passbolt d'un client."""

from ops.connectors import passbolt


def find_client_secrets_link(project_name: str) -> str | None:
    """Renvoie le lien public du dossier Passbolt du client, ou None s'il n'existe pas encore.

    Le dossier porte le nom du projet OpenProject (voir store_secret). Les
    autres outils n'enregistrent que ce lien, jamais un secret.
    """
    with passbolt.open_session() as session:
        folder = passbolt.find_folder_by_name(session, project_name)
    if folder is None:
        return None
    return passbolt.build_folder_link(folder["id"])
