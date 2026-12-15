"""Connecteur NetBox : API REST (clients = tenants, VM, applications)."""

import httpx

from ops.config import load_settings


def build_client() -> httpx.Client:
    """Crée un client HTTP authentifié sur l'API NetBox.

    Les jetons v2 de NetBox (nbt_<clé>.<secret>) s'envoient en « Bearer ».
    """
    settings = load_settings()
    return httpx.Client(
        base_url=settings.netbox_url,
        headers={
            "Authorization": f"Bearer {settings.netbox_api_token.get_secret_value()}",
            "Accept": "application/json",
        },
        timeout=10,
    )


def ping() -> str:
    """Vérifie l'accès API en lisant l'état du serveur (jeton exigé).

    Lève `httpx.HTTPError` si l'outil est injoignable ou le jeton refusé.
    """
    with build_client() as client:
        response = client.get("/api/status/")
        response.raise_for_status()
        return f"NetBox {response.json()['netbox-version']}"
