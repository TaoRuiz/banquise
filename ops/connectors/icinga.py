"""Connecteur Icinga : API REST du module Director (configuration des hosts)."""

import httpx

from ops.config import load_settings


def build_director_client() -> httpx.Client:
    """Crée un client HTTP authentifié sur l'API REST de Director.

    Director répond en JSON seulement si la requête le demande (en-tête
    Accept) ; sinon il renvoie la page HTML d'Icinga Web 2.
    """
    settings = load_settings()
    return httpx.Client(
        base_url=settings.icinga_director_url,
        auth=(settings.icinga_director_user, settings.icinga_director_password.get_secret_value()),
        headers={"Accept": "application/json"},
        timeout=10,
    )


def ping() -> str:
    """Vérifie l'accès à Director en listant les zones Icinga connues.

    Lève `httpx.HTTPError` si l'outil est injoignable ou les identifiants refusés.
    """
    with build_director_client() as client:
        response = client.get("/zones")
        response.raise_for_status()
        zone_count = len(response.json()["objects"])
        return f"Director joignable, {zone_count} zones configurées"
