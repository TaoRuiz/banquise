"""Création de la tâche OpenProject qui trace une intervention déjà faite, avec son temps."""

from datetime import date

from ops.actions.dry_run import announce_planned_write
from ops.actions.errors import ActionError
from ops.actions.read.find_project import find_project
from ops.connectors import openproject


def format_hours_as_iso_duration(hours: float) -> str:
    """Convertit des heures décimales en durée ISO 8601 attendue par OpenProject (1.5 → « PT1H30M »)."""
    total_minutes = round(hours * 60)
    return f"PT{total_minutes // 60}H{total_minutes % 60}M"


def create_task(
    project_identifier: str,
    subject: str,
    summary: str,
    spent_hours: float,
    assignee_login: str,
    dry_run: bool,
) -> str:
    """Crée une tâche clôturée, datée du jour, assignée et avec son temps passé.

    La tâche documente une intervention terminée (ex. fin du playbook) :
    - type : le premier type actif du projet (« Tâche » par défaut) ;
    - statut : le premier statut fermé de l'instance (« Clôturé ») ;
    - description : le récapitulatif fourni ;
    - temps : `spent_hours` saisies au nom de l'assigné, rattachées à la tâche.

    Idempotent : une tâche du même titre dans le projet (ouverte ou fermée)
    n'est ni recréée ni modifiée. Effet de bord (hors dry-run) : écritures dans
    OpenProject. Lève `ActionError` si l'assigné ou un statut fermé manque.
    """
    project = find_project(project_identifier)
    # Un projet archivé n'accepte plus de tâche, et OpenProject refuse même
    # d'en lister les tâches (403). L'archivage étant la dernière étape du
    # WF 4, sa tâche a été créée avant : relancer le playbook ne fait rien.
    if not project["active"]:
        return f"Projet « {project['name']} » archivé : aucune tâche ajoutée, rien à faire."
    today = date.today().isoformat()

    with openproject.build_client() as client:
        existing_task = openproject.find_work_package_by_subject(client, project["id"], subject)
        if existing_task is not None:
            return (
                f"Tâche « {subject} » déjà présente : rien à faire. "
                f"{openproject.build_work_package_link(existing_task['id'])}"
            )

        assignee = openproject.find_user_by_login(client, assignee_login)
        if assignee is None:
            raise ActionError(f"Utilisateur OpenProject « {assignee_login} » introuvable.")
        task_type = openproject.list_project_types(client, project["id"])[0]
        closed_status = next((status for status in openproject.list_statuses(client) if status["isClosed"]), None)
        if closed_status is None:
            raise ActionError("Aucun statut fermé dans OpenProject.")

        if dry_run:
            announce_planned_write(
                "openproject",
                f"créer la tâche « {subject} » ({task_type['name']}, {closed_status['name']}, {today}) "
                f"assignée à {assignee_login} dans « {project['name']} », puis saisir {spent_hours} h",
            )
            return "Dry-run : aucune écriture."

        task = openproject.create_work_package(
            client,
            project["id"],
            {
                "subject": subject,
                "description": {"raw": summary},
                "startDate": today,
                "dueDate": today,
                "_links": {
                    "type": {"href": task_type["_links"]["self"]["href"]},
                    "status": {"href": closed_status["_links"]["self"]["href"]},
                    "assignee": {"href": assignee["_links"]["self"]["href"]},
                },
            },
        )
        openproject.create_time_entry(
            client,
            {
                "hours": format_hours_as_iso_duration(spent_hours),
                "spentOn": today,
                "comment": {"raw": subject},
                "_links": {
                    "entity": {"href": task["_links"]["self"]["href"]},
                    "user": {"href": assignee["_links"]["self"]["href"]},
                },
            },
        )
    return (
        f"Tâche « {subject} » créée ({closed_status['name']}, {spent_hours} h saisies pour {assignee_login}). "
        f"{openproject.build_work_package_link(task['id'])}"
    )
