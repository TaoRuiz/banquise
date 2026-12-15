"""Point d'entrée de la commande `ops` (Typer).

Chaque sous-commande reste fine : elle lit ses arguments, appelle une action
ou un connecteur, puis affiche le résultat en français.
"""

import typer

app = typer.Typer(
    help="Automatisation de la saisie entre OpenProject, NetBox, Passbolt, Icinga et BookStack.",
    no_args_is_help=True,
)


@app.callback()
def main() -> None:
    """Commandes ops."""
