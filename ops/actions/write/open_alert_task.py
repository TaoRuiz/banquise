"""Ouverture de la tâche OpenProject d'une panne détectée par Icinga (WF 3)."""

from ops.actions.alert import IcingaAlert, load_open_alert_tasks, save_open_alert_tasks
from ops.actions.errors import ActionError
from ops.actions.read.find_project import find_project
from ops.config import load_settings
from ops.connectors import icinga, openproject


def build_alert_task_description(alert: IcingaAlert, client_name: str) -> str:
    """Description Markdown de la tâche : de quoi diagnostiquer sans chercher ailleurs."""
    return "\n".join([
        "Tâche ouverte automatiquement par la supervision (Icinga).",
        "",
        f"- **Client** : {client_name}",
        f"- **Host** : {alert.host}",
        f"- **Sonde** : {alert.probe_label}",
        f"- **État** : {alert.state}",
        f"- **Message** : {alert.output}",
        f"- **Supervision** : [état du host dans Icinga]({icinga.build_host_status_link(alert.host)})",
        "",
        "Un commentaire sera ajouté au retour à la normale. "
        "À clôturer à la main avec le temps passé et la cause.",
    ])


def open_alert_task(alert: IcingaAlert) -> str:
    """Crée la tâche de panne, assignée à l'admin sys, une seule fois par panne.

    Si une tâche est déjà ouverte pour cette alerte (fichier d'état), rien
    n'est créé : c'est une notification répétée de la même panne. La tâche
    garde le statut par défaut d'OpenProject (« Nouveau »).
    Effets de bord : écriture dans OpenProject, puis dans le fichier d'état.
    Lève `ActionError` si le projet ou l'assigné est introuvable.
    """
    open_alert_tasks = load_open_alert_tasks()
    if alert.state_key in open_alert_tasks:
        task_link = openproject.build_work_package_link(open_alert_tasks[alert.state_key])
        return f"Panne « {alert.state_key} » déjà suivie : rien à faire. {task_link}"

    project = find_project(alert.project_identifier)
    assignee_login = load_settings().alert_assignee_login

    with openproject.build_client() as client:
        assignee = openproject.find_user_by_login(client, assignee_login)
        if assignee is None:
            raise ActionError(f"Utilisateur OpenProject « {assignee_login} » introuvable.")
        task_type = openproject.list_project_types(client, project["id"])[0]
        task = openproject.create_work_package(
            client,
            project["id"],
            {
                "subject": f"Panne : {alert.probe_label} sur {alert.host}",
                "description": {"raw": build_alert_task_description(alert, project["name"])},
                "_links": {
                    "type": {"href": task_type["_links"]["self"]["href"]},
                    "assignee": {"href": assignee["_links"]["self"]["href"]},
                },
            },
        )

    # Mémorisé seulement après la création réussie : si OpenProject échoue,
    # la prochaine notification retentera la création.
    open_alert_tasks[alert.state_key] = task["id"]
    save_open_alert_tasks(open_alert_tasks)
    return (
        f"Tâche de panne « {alert.state_key} » créée et assignée à {assignee_login}. "
        f"{openproject.build_work_package_link(task['id'])}"
    )
