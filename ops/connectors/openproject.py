"""Connecteur OpenProject : API v3 (projets, tâches, temps passé)."""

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


def ping() -> str:
    """Vérifie l'accès API en lisant l'utilisateur propriétaire du jeton.

    Lève `httpx.HTTPError` si l'outil est injoignable ou le jeton refusé.
    """
    with build_client() as client:
        response = client.get("/api/v3/users/me")
        response.raise_for_status()
        return f"connecté en tant que « {response.json()['login']} »"
