"""Point d'entrée de la commande `ops` (Typer).

Chaque sous-commande reste fine : elle lit ses arguments, appelle une action
ou un connecteur, puis affiche le résultat en français.
"""

import json
import sys
from collections.abc import Callable
from enum import StrEnum

import httpx
import typer

from ops.actions.errors import ActionError
from ops.actions.read.list_client_servers import list_client_servers
from ops.actions.write.archive_client import archive_client
from ops.actions.write.archive_client_secrets import archive_client_secrets
from ops.actions.write.close_task import close_task
from ops.actions.write.create_host import HostingMode, VmType, create_host
from ops.actions.write.create_task import create_task
from ops.actions.write.create_vm import create_vm
from ops.actions.write.disable_client_hosts import disable_client_hosts
from ops.actions.write.mark_client_inactive import mark_client_inactive
from ops.actions.write.set_client_vms_offline import set_client_vms_offline
from ops.actions.write.store_secret import store_secret
from ops.actions.write.update_client_sheet import update_client_sheet
from ops.actions.write.update_task import update_task
from ops.actions.write.write_doc_page import write_doc_page
from ops.connectors import bookstack, icinga, netbox, openproject, passbolt

app = typer.Typer(
    help="Automatisation de la saisie entre OpenProject, NetBox, Passbolt, Icinga et BookStack.",
    no_args_is_help=True,
)
secret_app = typer.Typer(help="Secrets des clients dans Passbolt.", no_args_is_help=True)
app.add_typer(secret_app, name="secret")
vm_app = typer.Typer(help="Inventaire des VM dans NetBox.", no_args_is_help=True)
app.add_typer(vm_app, name="vm")
host_app = typer.Typer(help="Supervision des hosts dans Icinga (Director).", no_args_is_help=True)
app.add_typer(host_app, name="host")
client_sheet_app = typer.Typer(help="Fiche client (description du projet OpenProject).", no_args_is_help=True)
app.add_typer(client_sheet_app, name="client-sheet")
task_app = typer.Typer(help="Tâches et temps passé dans OpenProject.", no_args_is_help=True)
app.add_typer(task_app, name="task")
client_app = typer.Typer(help="Cycle de vie du client (inactivité, archivage).", no_args_is_help=True)
app.add_typer(client_app, name="client")
doc_app = typer.Typer(help="Documentation technique des clients dans BookStack.", no_args_is_help=True)
app.add_typer(doc_app, name="doc")

DRY_RUN_HELP = "Affiche les écritures prévues sans rien écrire."


def run_action_and_report(action: Callable[[], str]) -> None:
    """Exécute une action et affiche son compte rendu, ou l'erreur puis sort en code 1.

    Les messages d'erreur ne contiennent jamais de secret : httpx n'affiche
    que l'URL et le code HTTP, les erreurs d'ops sont rédigées sans valeur
    sensible.
    """
    try:
        report = action()
    except ActionError as error:
        typer.echo(f"Erreur : {error}", err=True)
        raise typer.Exit(code=1)
    except (httpx.HTTPError, passbolt.PassboltError) as error:
        typer.echo(f"Échec d'un appel API : {error}", err=True)
        raise typer.Exit(code=1)
    typer.echo(report)


def read_password_from_stdin() -> str:
    """Lit le mot de passe sur l'entrée standard (jamais en argument de la CLI).

    Ansible le transmet par `stdin` avec `no_log` ; un argument serait visible
    dans la liste des processus et l'historique du shell.
    """
    if sys.stdin.isatty():
        typer.echo("Erreur : le mot de passe se lit sur l'entrée standard (ex. via un pipe).", err=True)
        raise typer.Exit(code=2)
    password = sys.stdin.read().rstrip("\n")
    if not password:
        typer.echo("Erreur : mot de passe vide sur l'entrée standard.", err=True)
        raise typer.Exit(code=2)
    return password


def read_markdown_from_stdin() -> str:
    """Lit le contenu d'une page de doc (Markdown) sur l'entrée standard.

    Une page est longue et pleine de guillemets : la passer en argument
    serait fragile. Sort en code 2 si rien n'est fourni.
    """
    if sys.stdin.isatty():
        typer.echo("Erreur : le contenu de la page se lit sur l'entrée standard (ex. < page.md).", err=True)
        raise typer.Exit(code=2)
    markdown = sys.stdin.read()
    if not markdown.strip():
        typer.echo("Erreur : contenu de page vide sur l'entrée standard.", err=True)
        raise typer.Exit(code=2)
    return markdown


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
    except (httpx.HTTPError, passbolt.PassboltError) as error:
        # Le message d'httpx contient l'URL et le code HTTP, jamais les
        # en-têtes ; ceux de PassboltError ne reprennent aucune clé : aucun
        # secret ne peut s'afficher ici.
        typer.echo(f"{tool} : échec ({error})", err=True)
        raise typer.Exit(code=1)
    typer.echo(f"{tool} : OK, {description}")


@secret_app.command("store")
def secret_store(
    project: str = typer.Argument(help="Identifiant du projet OpenProject du client."),
    name: str = typer.Argument(help="Nom du secret (ex. « SSH root vm-web-01 »)."),
    username: str = typer.Option(..., help="Identifiant associé au mot de passe."),
    uri: str = typer.Option(..., help="Adresse du service (ex. ssh://vm-web-01)."),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Range un mot de passe, lu sur l'entrée standard, dans le dossier Passbolt du client."""
    # En dry-run rien n'est écrit : inutile d'exiger le mot de passe.
    password = "" if dry_run else read_password_from_stdin()
    run_action_and_report(lambda: store_secret(project, name, username, uri, password, dry_run))


@vm_app.command("create")
def vm_create(
    project: str = typer.Argument(help="Identifiant du projet OpenProject du client."),
    name: str = typer.Argument(help="Nom de la VM (ex. vm-web-01)."),
    application: str = typer.Option(..., help="Application hébergée (ex. https://boulangerie-martin.fr)."),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Inscrit une VM dans NetBox, rattachée au client, avec le lien vers ses secrets."""
    run_action_and_report(lambda: create_vm(project, name, application, dry_run))


@host_app.command("create")
def host_create(
    project: str = typer.Argument(help="Identifiant du projet OpenProject du client."),
    name: str = typer.Argument(help="Nom du host (en général celui de la VM)."),
    address: str = typer.Option(..., help="Adresse IP ou nom DNS supervisé."),
    vm_type: VmType = typer.Option(..., help="Type de VM, choisit le template en dédié."),
    hosting_mode: HostingMode = typer.Option(..., help="Hébergement dédié ou mutualisé."),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Met un host en supervision dans Icinga via Director, puis déploie."""
    run_action_and_report(lambda: create_host(project, name, address, vm_type, hosting_mode, dry_run))


@client_sheet_app.command("update")
def client_sheet_update(
    project: str = typer.Argument(help="Identifiant du projet OpenProject du client."),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Recalcule la fiche client (serveurs, supervision, lien Passbolt) et l'écrit."""
    run_action_and_report(lambda: update_client_sheet(project, dry_run))


@task_app.command("create")
def task_create(
    project: str = typer.Argument(help="Identifiant du projet OpenProject du client."),
    subject: str = typer.Argument(help="Titre de la tâche (sert aussi à éviter les doublons)."),
    summary: str = typer.Option(..., help="Récapitulatif de l'intervention (Markdown)."),
    spent_hours: float = typer.Option(..., help="Temps passé en heures (ex. 0.5)."),
    assignee: str = typer.Option(..., help="Login OpenProject de la personne qui a fait l'intervention."),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Crée une tâche clôturée du jour, assignée, avec le temps passé."""
    run_action_and_report(lambda: create_task(project, subject, summary, spent_hours, assignee, dry_run))


@task_app.command("close")
def task_close(
    project: str = typer.Argument(help="Identifiant du projet OpenProject du client."),
    task_id: int = typer.Argument(help="Numéro de la tâche à clôturer."),
    comment: str = typer.Option(..., help="Ce qui a été fait (Markdown, sans secret)."),
    spent_hours: float = typer.Option(..., help="Temps passé en heures (ex. 0.25)."),
    assignee: str = typer.Option(..., help="Login OpenProject de la personne qui a fait l'intervention."),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Clôture une tâche existante : commentaire, temps passé, statut fermé."""
    run_action_and_report(lambda: close_task(project, task_id, comment, spent_hours, assignee, dry_run))


@task_app.command("update")
def task_update(
    project: str = typer.Argument(help="Identifiant du projet OpenProject du client."),
    task_id: int = typer.Argument(help="Numéro de la tâche à mettre à jour."),
    comment: str = typer.Option(..., help="Compte rendu validé par le dev (Markdown, sans secret)."),
    spent_hours: float | None = typer.Option(None, help="Temps passé en heures (ex. 1.5), avec --assignee."),
    assignee: str | None = typer.Option(None, help="Login OpenProject de la personne qui a fait le travail."),
    status: str | None = typer.Option(None, help="Nouveau statut, nom exact (ex. « En cours »)."),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Met à jour une tâche sans la clôturer : commentaire, temps passé, statut."""
    run_action_and_report(
        lambda: update_task(project, task_id, comment, spent_hours, assignee, status, dry_run)
    )


@doc_app.command("write")
def doc_write(
    project: str = typer.Argument(help="Identifiant du projet OpenProject du client."),
    title: str = typer.Argument(help="Titre exact de la page (sert aussi à la retrouver)."),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Crée ou met à jour une page du livre BookStack du client ; contenu Markdown sur l'entrée standard."""
    # Lu même en dry-run : il faut le contenu pour savoir si la page change.
    markdown = read_markdown_from_stdin()
    run_action_and_report(lambda: write_doc_page(project, title, markdown, dry_run))


# --- Mise en inactivité d'un client (WF 4) : une commande par outil, toutes à
# l'échelle du client, dans l'ordre du playbook deactivate_client.yml.

PROJECT_ARGUMENT_HELP = "Identifiant du projet OpenProject du client."


@vm_app.command("list")
def vm_list(project: str = typer.Argument(help=PROJECT_ARGUMENT_HELP)) -> None:
    """Liste les VM du client en JSON (nom, statut, application, mode d'hébergement), pour les playbooks."""
    run_action_and_report(lambda: json.dumps(list_client_servers(project), ensure_ascii=False))


@vm_app.command("offline")
def vm_offline(
    project: str = typer.Argument(help=PROJECT_ARGUMENT_HELP),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Passe toutes les VM du client en « offline » dans NetBox."""
    run_action_and_report(lambda: set_client_vms_offline(project, dry_run))


@host_app.command("disable")
def host_disable(
    project: str = typer.Argument(help=PROJECT_ARGUMENT_HELP),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Désactive la supervision de tous les hosts du client, puis déploie."""
    run_action_and_report(lambda: disable_client_hosts(project, dry_run))


@secret_app.command("archive")
def secret_archive(
    project: str = typer.Argument(help=PROJECT_ARGUMENT_HELP),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Déplace le dossier Passbolt du client dans « Archives » (accès restreint)."""
    run_action_and_report(lambda: archive_client_secrets(project, dry_run))


@client_app.command("mark-inactive")
def client_mark_inactive(
    project: str = typer.Argument(help=PROJECT_ARGUMENT_HELP),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Marque le client inactif depuis aujourd'hui (NetBox), pour la fiche client."""
    run_action_and_report(lambda: mark_client_inactive(project, dry_run))


@client_app.command("archive")
def client_archive(
    project: str = typer.Argument(help=PROJECT_ARGUMENT_HELP),
    dry_run: bool = typer.Option(False, "--dry-run", help=DRY_RUN_HELP),
) -> None:
    """Archive le projet OpenProject du client (à faire en dernier)."""
    run_action_and_report(lambda: archive_client(project, dry_run))
