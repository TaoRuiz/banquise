"""Point d'entrée de la commande `ops` (Typer).

Chaque sous-commande reste fine : elle lit ses arguments, appelle une action
ou un connecteur, puis affiche le résultat en français.
"""

from collections.abc import Callable
from enum import StrEnum

import httpx
import typer

from ops.connectors import bookstack, icinga, netbox, openproject, passbolt

app = typer.Typer(
    help="Automatisation de la saisie entre OpenProject, NetBox, Passbolt, Icinga et BookStack.",
    no_args_is_help=True,
)


class Tool(StrEnum):
    """Outils joignables par `ops ping`."""

    openproject = "openproject"
    netbox = "netbox"
    bookstack = "bookstack"
    icinga = "icinga"
    passbolt = "passbolt"


@app.callback()
def main() -> None:
    """Commandes ops."""
    # Callback vide mais nécessaire : sans lui, Typer transforme une CLI à une
    # seule commande en commande racine (`ops openproject` au lieu de
    # `ops ping openproject`).


PING_BY_TOOL: dict[Tool, Callable[[], str]] = {
    Tool.openproject: openproject.ping,
    Tool.netbox: netbox.ping,
    Tool.bookstack: bookstack.ping,
    Tool.icinga: icinga.ping,
    Tool.passbolt: passbolt.ping,
}


@app.command()
def ping(tool: Tool = typer.Argument(help="Outil à tester.")) -> None:
    """Vérifie qu'un outil est joignable et que son accès API est accepté."""
    try:
        description = PING_BY_TOOL[tool]()
    except (httpx.HTTPError, passbolt.PassboltCliError) as error:
        # Le message d'httpx contient l'URL et le code HTTP, jamais les
        # en-têtes ; celui de go-passbolt-cli ne reprend pas la clé : aucun
        # secret ne peut s'afficher ici.
        typer.echo(f"{tool} : échec ({error})", err=True)
        raise typer.Exit(code=1)
    typer.echo(f"{tool} : OK, {description}")
