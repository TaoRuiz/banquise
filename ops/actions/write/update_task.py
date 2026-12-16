"""Mise à jour d'une tâche OpenProject existante, sans la clôturer (WF 2, cas 1 et 2).

Pensée pour un dev assisté de Claude Code : une fois le travail validé par le
dev, la tâche reçoit son compte rendu, éventuellement le temps passé et un
nouveau statut.
"""

from datetime import date

from ops.actions.dry_run import announce_planned_write
from ops.actions.errors import ActionError
from ops.actions.read.find_project import find_project
from ops.actions.write.create_task import format_hours_as_iso_duration
from ops.connectors import openproject


def update_task(
    project_identifier: str,
    task_id: int,
    comment: str,
    spent_hours: float | None,
    assignee_login: str | None,
    status_name: str | None,
    dry_run: bool,
) -> str:
    """Met à jour la tâche n° `task_id` du projet : commentaire, temps et statut.

    - commentaire : obligatoire, compte rendu validé par le dev (Markdown,
      jamais de secret) ;
    - temps : `spent_hours` au nom de `assignee_login`, les deux ensemble ou
      aucun ;
    - statut : nom exact d'un statut OpenProject (ex. « En cours ») ; omis,
      la tâche garde le sien. Pour clôturer, `close_task` existe.

    Idempotent : si la tâche porte déjà ce commentaire exact, rien n'est
    écrit (le temps n'est jamais saisi deux fois). Effet de bord (hors
    dry-run) : écritures dans OpenProject. Lève `ActionError` si la tâche
    n'appartient pas au client, si le temps est donné sans assigné (ou
    l'inverse), ou si le statut ou l'utilisateur est introuvable.
    """
    if (spent_hours is None) != (assignee_login is None):
        raise ActionError("Le temps passé et l'assigné vont ensemble : donner les deux, ou aucun.")

    project = find_project(project_identifier)

    with openproject.build_client() as client:
        task = openproject.get_work_package(client, task_id)
        if task is None or not task["_links"]["project"]["href"].endswith(f"/projects/{project['id']}"):
            raise ActionError(f"Tâche n° {task_id} introuvable dans le projet « {project['name']} ».")
        task_link = openproject.build_work_package_link(task_id)

        # Le commentaire sert de clé d'idempotence : relancer la même commande
        # ne doit ni dupliquer le compte rendu ni saisir le temps deux fois.
        if comment.strip() in openproject.list_work_package_comments(client, task_id):
            return f"Tâche n° {task_id} : ce commentaire est déjà présent, rien à faire. {task_link}"

        user = None
        if assignee_login is not None:
            user = openproject.find_user_by_login(client, assignee_login)
            if user is None:
                raise ActionError(f"Utilisateur OpenProject « {assignee_login} » introuvable.")

        new_status = None
        if status_name is not None:
            new_status = find_status_by_name(openproject.list_statuses(client), status_name)
            # Statut déjà en place : on ne réécrit pas la tâche pour rien.
            if new_status["_links"]["self"]["href"] == task["_links"]["status"]["href"]:
                new_status = None

        planned_changes = describe_planned_changes(spent_hours, assignee_login, new_status)
        if dry_run:
            announce_planned_write(
                "openproject", f"commenter la tâche n° {task_id} « {task['subject']} »{planned_changes}"
            )
            return "Dry-run : aucune écriture."

        # Même ordre que close_task : commentaire et temps d'abord, statut en
        # dernier.
        openproject.add_work_package_comment(client, task_id, comment)
        if user is not None:
            openproject.create_time_entry(
                client,
                {
                    "hours": format_hours_as_iso_duration(spent_hours),
                    "spentOn": date.today().isoformat(),
                    "comment": {"raw": task["subject"]},
                    "_links": {
                        "entity": {"href": task["_links"]["self"]["href"]},
                        "user": {"href": user["_links"]["self"]["href"]},
                    },
                },
            )
        if new_status is not None:
            # Relu : le commentaire et le temps ont changé le lockVersion de la tâche.
            task = openproject.get_work_package(client, task_id)
            openproject.update_work_package(
                client, task, {"_links": {"status": {"href": new_status["_links"]["self"]["href"]}}}
            )
    return f"Tâche n° {task_id} mise à jour : commentaire ajouté{planned_changes}. {task_link}"


def find_status_by_name(statuses: list[dict], status_name: str) -> dict:
    """Renvoie le statut OpenProject de ce nom exact.

    Lève `ActionError` avec la liste des statuts existants s'il n'existe pas.
    """
    status = next((status for status in statuses if status["name"] == status_name), None)
    if status is None:
        available_names = ", ".join(f"« {status['name']} »" for status in statuses)
        raise ActionError(f"Statut « {status_name} » introuvable. Statuts possibles : {available_names}.")
    return status


def describe_planned_changes(spent_hours: float | None, assignee_login: str | None, new_status: dict | None) -> str:
    """Décrit le temps et le statut prévus, pour les comptes rendus (chaîne vide s'il n'y a rien)."""
    description = ""
    if spent_hours is not None:
        description += f", {spent_hours} h saisies pour {assignee_login}"
    if new_status is not None:
        description += f", statut « {new_status['name']} »"
    return description
