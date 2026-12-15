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


def find_host(client: httpx.Client, host_name: str) -> dict | None:
    """Lit un host (ou template de host) Director par son nom, None s'il n'existe pas."""
    response = client.get("/host", params={"name": host_name})
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return response.json()


def create_host(client: httpx.Client, payload: dict) -> None:
    """Crée un objet host dans Director (pas encore actif dans Icinga avant déploiement)."""
    client.post("/host", json=payload).raise_for_status()


def disable_host(client: httpx.Client, host_name: str) -> None:
    """Désactive un host dans Director (conservé, mais plus envoyé à Icinga 2 au prochain déploiement).

    Effet de bord : écriture dans Director, actif après `deploy_configuration`.
    """
    client.post("/host", params={"name": host_name}, json={"disabled": True}).raise_for_status()


def deploy_configuration(client: httpx.Client) -> None:
    """Déploie la configuration Director vers Icinga 2, qui la recharge.

    Effet de bord : tous les changements en attente dans Director deviennent actifs.
    """
    client.post("/config/deploy").raise_for_status()


def build_host_status_link(host_name: str) -> str:
    """Lien public vers la page d'état du host dans Icinga Web 2 (module Icinga DB)."""
    return f"{load_settings().icinga_web_public_url}/icingadb/host?name={host_name}"


def ping() -> str:
    """Vérifie l'accès à Director en listant les zones Icinga connues.

    Lève `httpx.HTTPError` si l'outil est injoignable ou les identifiants refusés.
    """
    with build_director_client() as client:
        response = client.get("/zones")
        response.raise_for_status()
        zone_count = len(response.json()["objects"])
        return f"Director joignable, {zone_count} zones configurées"
