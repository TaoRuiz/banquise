"""Clôture d'une tâche OpenProject existante, avec le temps passé (ex. demande client, WF 2)."""

from datetime import date

from ops.actions.dry_run import announce_planned_write
from ops.actions.errors import ActionError
from ops.actions.read.find_project import find_project
from ops.actions.write.create_task import format_hours_as_iso_duration
from ops.connectors import openproject


def close_task(
    project_identifier: str,
    task_id: int,
    comment: str,
    spent_hours: float,
    assignee_login: str,
    dry_run: bool,
) -> str:
    """Clôture la tâche n° `task_id` du projet : commentaire, temps passé, statut fermé.

    - commentaire : ce qui a été fait (Markdown, jamais de secret : un lien
      Passbolt suffit) ;
    - temps : `spent_hours` au nom de `assignee_login`, rattachées à la tâche ;
    - statut : le premier statut fermé de l'instance (« Clôturé »).

    Idempotent : une tâche déjà fermée n'est pas touchée (le temps n'est
    jamais saisi deux fois). Effet de bord (hors dry-run) : écritures dans
    OpenProject. Lève `ActionError` si la tâche n'existe pas, n'appartient
    pas au projet du client, ou si l'utilisateur est introuvable.
    """
    project = find_project(project_identifier)

    with openproject.build_client() as client:
        task = openproject.get_work_package(client, task_id)
        if task is None or not task["_links"]["project"]["href"].endswith(f"/projects/{project['id']}"):
            raise ActionError(f"Tâche n° {task_id} introuvable dans le projet « {project['name']} ».")
        task_link = openproject.build_work_package_link(task_id)

        statuses = openproject.list_statuses(client)
        current_status = next(
            status for status in statuses if status["_links"]["self"]["href"] == task["_links"]["status"]["href"]
        )
        if current_status["isClosed"]:
            return f"Tâche n° {task_id} déjà fermée ({current_status['name']}) : rien à faire. {task_link}"

        user = openproject.find_user_by_login(client, assignee_login)
        if user is None:
            raise ActionError(f"Utilisateur OpenProject « {assignee_login} » introuvable.")
        closed_status = next(status for status in statuses if status["isClosed"])

        if dry_run:
            announce_planned_write(
                "openproject",
                f"commenter la tâche n° {task_id} « {task['subject']} », saisir {spent_hours} h "
                f"pour {assignee_login}, puis la passer en « {closed_status['name']} »",
            )
            return "Dry-run : aucune écriture."

        # Ordre : commentaire et temps d'abord, statut en dernier. Si un appel
        # échoue, la tâche reste ouverte et l'admin voit ce qui manque.
        openproject.add_work_package_comment(client, task_id, comment)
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
        # Relu : le commentaire et le temps ont changé le lockVersion de la tâche.
        task = openproject.get_work_package(client, task_id)
        openproject.update_work_package(
            client, task, {"_links": {"status": {"href": closed_status["_links"]["self"]["href"]}}}
        )
    return (
        f"Tâche n° {task_id} clôturée ({closed_status['name']}, {spent_hours} h saisies pour {assignee_login}). "
        f"{task_link}"
    )
