"""Écriture d'une page de doc technique d'un client dans BookStack (WF 2, cas 1 et 2).

Pensée pour un dev assisté de Claude Code : une fois la doc validée par le
dev, elle est rangée dans le livre BookStack du client.
"""

from ops.actions.dry_run import announce_planned_write
from ops.actions.read.find_project import find_project
from ops.connectors import bookstack


def write_doc_page(project_identifier: str, page_title: str, markdown: str, dry_run: bool) -> str:
    """Crée ou met à jour la page `page_title` dans le livre du client.

    - livre : un par client, au nom du projet OpenProject, créé s'il manque ;
    - page : retrouvée par son titre exact ; créée si absente, mise à jour si
      son contenu diffère (BookStack garde l'historique des révisions).

    `markdown` ne doit contenir aucun secret, seulement des liens Passbolt.
    Idempotent : une page au contenu identique n'est pas réécrite.
    Effet de bord (hors dry-run) : écritures dans BookStack. Renvoie un
    compte rendu avec le lien de la page.
    """
    project = find_project(project_identifier)
    book_name = project["name"]

    with bookstack.build_client() as client:
        book = bookstack.find_book_by_name(client, book_name)
        existing_page = bookstack.find_page_in_book(client, book["id"], page_title) if book else None

        # Comparaison sans espaces de bord : un saut de ligne final ajouté par
        # l'éditeur ou le shell ne doit pas créer une révision pour rien.
        if existing_page is not None and existing_page["markdown"].strip() == markdown.strip():
            return (
                f"Page « {page_title} » déjà à jour dans le livre « {book_name} » : rien à faire. "
                f"{bookstack.build_page_link(existing_page['id'])}"
            )

        if dry_run:
            if book is None:
                announce_planned_write("bookstack", f"créer le livre « {book_name} »")
            planned_write = "mettre à jour" if existing_page else "créer"
            announce_planned_write("bookstack", f"{planned_write} la page « {page_title} » dans « {book_name} »")
            return "Dry-run : aucune écriture."

        if book is None:
            book = bookstack.create_book(client, book_name)

        if existing_page is not None:
            bookstack.update_page_markdown(client, existing_page["id"], markdown)
            return (
                f"Page « {page_title} » mise à jour dans le livre « {book_name} » (révision précédente conservée). "
                f"{bookstack.build_page_link(existing_page['id'])}"
            )

        created_page = bookstack.create_page(client, book["id"], page_title, markdown)
    return (
        f"Page « {page_title} » créée dans le livre « {book_name} ». "
        f"{bookstack.build_page_link(created_page['id'])}"
    )
