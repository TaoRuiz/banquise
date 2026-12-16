"""Connecteur OpenProject : API v3 (projets, tâches, temps passé)."""

import json

import httpx

from ops.config import load_settings


def build_client() -> httpx.Client:
    """Crée un client HTTP authentifié sur l'API OpenProject.

    OpenProject attend le jeton d'API en authentification Basic, avec le nom
    d'utilisateur fixe « apikey ».
    """
    settings = load_settings()
    return httpx.Client(
        base_url=settings.openproject_url,
        auth=("apikey", settings.openproject_api_token.get_secret_value()),
        timeout=10,
    )


def get_project(client: httpx.Client, identifier: str) -> dict | None:
    """Lit un projet par son identifiant (ex. boulangerie-martin), None s'il n'existe pas."""
    response = client.get(f"/api/v3/projects/{identifier}")
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def find_work_package_by_subject(client: httpx.Client, project_id: int, subject: str) -> dict | None:
    """Cherche une tâche du projet par son titre exact, ouverte ou fermée.

    Sans filtre de statut, OpenProject ne renvoie que les tâches ouvertes :
    le filtre « status * » inclut les tâches clôturées.
    """
    filters = json.dumps([
        {"subject": {"operator": "~", "values": [subject]}},
        {"status": {"operator": "*", "values": []}},
    ])
    response = client.get(f"/api/v3/projects/{project_id}/work_packages", params={"filters": filters})
    response.raise_for_status()
    work_packages = response.json()["_embedded"]["elements"]
    return next((work_package for work_package in work_packages if work_package["subject"] == subject), None)


def list_project_types(client: httpx.Client, project_id: int) -> list[dict]:
    """Types de tâches actifs dans le projet, dans l'ordre de l'administration."""
    response = client.get(f"/api/v3/projects/{project_id}/types")
    response.raise_for_status()
    return response.json()["_embedded"]["elements"]


def list_statuses(client: httpx.Client) -> list[dict]:
    """Statuts de tâches de l'instance, dans l'ordre de l'administration."""
    response = client.get("/api/v3/statuses")
    response.raise_for_status()
    return response.json()["_embedded"]["elements"]


def find_user_by_login(client: httpx.Client, login: str) -> dict | None:
    """Cherche un utilisateur par son login exact, None s'il n'existe pas."""
    filters = json.dumps([{"login": {"operator": "=", "values": [login]}}])
    response = client.get("/api/v3/users", params={"filters": filters})
    response.raise_for_status()
    users = response.json()["_embedded"]["elements"]
    return users[0] if users else None


def create_work_package(client: httpx.Client, project_id: int, payload: dict) -> dict:
    """Crée une tâche dans le projet et la renvoie. Effet de bord : écriture dans OpenProject."""
    response = client.post(f"/api/v3/projects/{project_id}/work_packages", json=payload)
    response.raise_for_status()
    return response.json()


def create_time_entry(client: httpx.Client, payload: dict) -> dict:
    """Saisit du temps passé. Effet de bord : écriture dans OpenProject."""
    response = client.post("/api/v3/time_entries", json=payload)
    response.raise_for_status()
    return response.json()


def get_work_package(client: httpx.Client, work_package_id: int) -> dict | None:
    """Lit une tâche par son numéro, None si elle n'existe pas (ou n'est pas visible)."""
    response = client.get(f"/api/v3/work_packages/{work_package_id}")
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def update_work_package(client: httpx.Client, work_package: dict, changes: dict) -> None:
    """Modifie une tâche (PATCH partiel). Effet de bord : écriture dans OpenProject.

    OpenProject exige le `lockVersion` lu avec la tâche : une modification
    faite entre-temps par quelqu'un d'autre est refusée (409) au lieu d'être
    écrasée.
    """
    client.patch(
        f"/api/v3/work_packages/{work_package['id']}",
        json={"lockVersion": work_package["lockVersion"], **changes},
    ).raise_for_status()


def add_work_package_comment(client: httpx.Client, work_package_id: int, markdown: str) -> None:
    """Ajoute un commentaire (Markdown) à l'activité d'une tâche. Effet de bord : écriture dans OpenProject."""
    client.post(
        f"/api/v3/work_packages/{work_package_id}/activities",
        json={"comment": {"raw": markdown}},
    ).raise_for_status()


def list_work_package_comments(client: httpx.Client, work_package_id: int) -> list[str]:
    """Textes (Markdown, sans espaces de bord) des commentaires d'une tâche.

    L'activité mélange commentaires et changements d'attributs : ces
    derniers ont un commentaire vide et sont écartés.
    """
    response = client.get(f"/api/v3/work_packages/{work_package_id}/activities")
    response.raise_for_status()
    activities = response.json()["_embedded"]["elements"]
    comments = (activity.get("comment", {}).get("raw") or "" for activity in activities)
    return [comment.strip() for comment in comments if comment.strip()]


def build_work_package_link(work_package_id: int) -> str:
    """Lien public (navigateur) vers une tâche."""
    return f"{load_settings().openproject_public_url}/work_packages/{work_package_id}"


def update_project_description(client: httpx.Client, project_id: int, markdown: str) -> None:
    """Remplace la description du projet (Markdown). Effet de bord : écriture dans OpenProject."""
    client.patch(f"/api/v3/projects/{project_id}", json={"description": {"raw": markdown}}).raise_for_status()


def archive_project(client: httpx.Client, project_id: int) -> None:
    """Archive un projet : il reste lisible, mais plus modifiable.

    OpenProject refuse (403) d'archiver un projet déjà archivé : vérifier
    son attribut `active` avant. Effet de bord : écriture dans OpenProject.
    """
    client.patch(f"/api/v3/projects/{project_id}", json={"active": False}).raise_for_status()


def ping() -> str:
    """Vérifie l'accès API en lisant l'utilisateur propriétaire du jeton.

    Lève `httpx.HTTPError` si l'outil est injoignable ou le jeton refusé.
    """
    with build_client() as client:
        response = client.get("/api/v3/users/me")
        response.raise_for_status()
        return f"connecté en tant que « {response.json()['login']} »"
