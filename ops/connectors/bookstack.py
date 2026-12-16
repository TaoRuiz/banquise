"""Connecteur BookStack : API REST (procédures génériques et doc technique des clients)."""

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


def find_book_by_name(client: httpx.Client, name: str) -> dict | None:
    """Cherche un livre par son nom exact, None s'il n'existe pas."""
    response = client.get("/api/books", params={"filter[name]": name})
    response.raise_for_status()
    books = response.json()["data"]
    return books[0] if books else None


def create_book(client: httpx.Client, name: str) -> dict:
    """Crée un livre et le renvoie. Effet de bord : écriture dans BookStack."""
    response = client.post("/api/books", json={"name": name})
    response.raise_for_status()
    return response.json()


def find_page_in_book(client: httpx.Client, book_id: int, name: str) -> dict | None:
    """Lit une page du livre par son titre exact (contenu Markdown compris), None si absente.

    La liste de l'API ne renvoie pas le contenu : la page trouvée est relue.
    """
    response = client.get("/api/pages", params={"filter[book_id]": book_id, "filter[name]": name})
    response.raise_for_status()
    pages = response.json()["data"]
    if not pages:
        return None
    page_response = client.get(f"/api/pages/{pages[0]['id']}")
    page_response.raise_for_status()
    return page_response.json()


def create_page(client: httpx.Client, book_id: int, name: str, markdown: str) -> dict:
    """Crée une page Markdown dans le livre et la renvoie. Effet de bord : écriture dans BookStack."""
    response = client.post("/api/pages", json={"book_id": book_id, "name": name, "markdown": markdown})
    response.raise_for_status()
    return response.json()


def update_page_markdown(client: httpx.Client, page_id: int, markdown: str) -> None:
    """Remplace le contenu d'une page ; BookStack en garde l'ancienne révision.

    Effet de bord : écriture dans BookStack.
    """
    client.put(f"/api/pages/{page_id}", json={"markdown": markdown}).raise_for_status()


def build_page_link(page_id: int) -> str:
    """Lien public (navigateur) vers une page.

    BookStack redirige « /link/<id> » vers l'adresse de la page : le lien
    reste valable si la page ou son livre change de nom.
    """
    return f"{load_settings().bookstack_public_url}/link/{page_id}"


def ping() -> str:
    """Vérifie l'accès API en lisant les informations système (jeton exigé).

    Lève `httpx.HTTPError` si l'outil est injoignable ou le jeton refusé.
    """
    with build_client() as client:
        response = client.get("/api/system")
        response.raise_for_status()
        return f"BookStack {response.json()['version']}"
