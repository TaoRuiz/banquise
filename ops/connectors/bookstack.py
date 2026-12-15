"""Connecteur BookStack : API REST (procédures génériques)."""

import httpx

from ops.config import load_settings


def build_client() -> httpx.Client:
    """Crée un client HTTP authentifié sur l'API BookStack.

    BookStack attend l'en-tête « Authorization: Token <id>:<secret> ».
    """
    settings = load_settings()
    return httpx.Client(
        base_url=settings.bookstack_url,
        headers={"Authorization": f"Token {settings.bookstack_api_token.get_secret_value()}"},
        timeout=10,
    )


def ping() -> str:
    """Vérifie l'accès API en lisant les informations système (jeton exigé).

    Lève `httpx.HTTPError` si l'outil est injoignable ou le jeton refusé.
    """
    with build_client() as client:
        response = client.get("/api/system")
        response.raise_for_status()
        return f"BookStack {response.json()['version']}"
