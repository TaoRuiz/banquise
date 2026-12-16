"""Commentaire de retour à la normale sur la tâche d'une panne (WF 3)."""

from ops.actions.alert import IcingaAlert, load_open_alert_tasks, save_open_alert_tasks
from ops.connectors import openproject


def comment_alert_recovery(alert: IcingaAlert) -> str:
    """Signale le retour à la normale sur la tâche de la panne, sans la clôturer.

    L'admin sys clôture lui-même la tâche, avec le temps passé et la cause.
    L'alerte est ensuite oubliée : une nouvelle panne ouvrira une nouvelle
    tâche. Sans tâche connue pour l'alerte (panne antérieure au webhook…),
    rien n'est fait.
    Effets de bord : écriture dans OpenProject, puis dans le fichier d'état.
    """
    open_alert_tasks = load_open_alert_tasks()
    task_id = open_alert_tasks.get(alert.state_key)
    if task_id is None:
        return f"Retour à la normale de « {alert.state_key} » sans tâche de panne connue : rien à faire."

    with openproject.build_client() as client:
        openproject.add_work_package_comment(
            client,
            task_id,
            f"Retour à la normale détecté par Icinga : **{alert.state}** ({alert.output}).",
        )

    del open_alert_tasks[alert.state_key]
    save_open_alert_tasks(open_alert_tasks)
    return (
        f"Retour à la normale de « {alert.state_key} » commenté sur la tâche. "
        f"{openproject.build_work_package_link(task_id)}"
    )
