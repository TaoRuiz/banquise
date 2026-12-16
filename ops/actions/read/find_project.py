"""Lecture du projet OpenProject d'un client, point de départ de chaque workflow."""

from ops.actions.errors import ActionError
from ops.connectors import openproject


def find_project(project_identifier: str) -> dict:
    """Renvoie le projet OpenProject du client (id, nom, identifiant…).

    Le projet est créé par le chef de projet avant tout playbook : s'il
    n'existe pas, c'est une erreur de saisie de l'identifiant.
    Lève `ActionError` si le projet est introuvable.
    """
    with openproject.build_client() as client:
        project = openproject.get_project(client, project_identifier)
    if project is None:
        raise ActionError(
            f"Projet OpenProject « {project_identifier} » introuvable : il doit être créé avant le playbook."
        )
    return project
