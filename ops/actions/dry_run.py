"""Affichage des écritures prévues en mode --dry-run."""

import typer


def announce_planned_write(tool: str, description: str) -> None:
    """Affiche une écriture qui serait faite, sans la faire.

    `description` ne doit jamais contenir de secret : elle s'affiche telle quelle.
    """
    typer.echo(f"[dry-run] {tool} : {description}")
