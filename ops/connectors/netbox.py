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


def find_first_object(client: httpx.Client, endpoint: str, filters: dict[str, str]) -> dict | None:
    """Renvoie le premier objet de `endpoint` qui correspond aux filtres, sinon None.

    Ex. : find_first_object(client, "/api/tenancy/tenants/", {"slug": "boulangerie-martin"}).
    """
    response = client.get(endpoint, params=filters)
    response.raise_for_status()
    results = response.json()["results"]
    return results[0] if results else None


def list_objects(client: httpx.Client, endpoint: str, filters: dict[str, str]) -> list[dict]:
    """Renvoie les objets de `endpoint` qui correspondent aux filtres.

    Une seule page de 1000 résultats : largement assez pour un client.
    """
    response = client.get(endpoint, params={**filters, "limit": "1000"})
    response.raise_for_status()
    return response.json()["results"]


def create_object(client: httpx.Client, endpoint: str, payload: dict) -> dict:
    """Crée un objet sur `endpoint` et le renvoie. Effet de bord : écriture dans NetBox."""
    response = client.post(endpoint, json=payload)
    response.raise_for_status()
    return response.json()


def update_object(client: httpx.Client, endpoint: str, object_id: int, changes: dict) -> dict:
    """Modifie les champs `changes` d'un objet (PATCH partiel). Effet de bord : écriture dans NetBox."""
    response = client.patch(f"{endpoint}{object_id}/", json=changes)
    response.raise_for_status()
    return response.json()


def build_public_link(object_path: str) -> str:
    """Lien public (navigateur) vers un objet, ex. « /virtualization/virtual-machines/3/ »."""
    return f"{load_settings().netbox_public_url}{object_path}"


def ping() -> str:
    """Vérifie l'accès API en lisant l'état du serveur (jeton exigé).

    Lève `httpx.HTTPError` si l'outil est injoignable ou le jeton refusé.
    """
    with build_client() as client:
        response = client.get("/api/status/")
        response.raise_for_status()
        return f"NetBox {response.json()['netbox-version']}"
