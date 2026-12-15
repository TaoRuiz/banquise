"""Alerte Icinga reçue par le webhook (WF 3), et mémoire anti-doublon des tâches de panne.

Anti-doublon : tant qu'une panne dure, Icinga renvoie la même notification
à intervalle régulier. Le fichier d'état associe chaque alerte (clé
« host!service ») à l'id de la tâche OpenProject ouverte pour elle : une
alerte persistante ne crée donc qu'une seule tâche. La clé est oubliée au
retour à la normale, et une nouvelle panne ouvrira une nouvelle tâche.
"""

import json
import os
from dataclasses import dataclass
from pathlib import Path

from ops.config import REPOSITORY_ROOT, load_settings


@dataclass(frozen=True)
class IcingaAlert:
    """Notification d'Icinga, telle que l'envoie la commande de notification.

    `service` est vide pour une alerte de host. `project_identifier` vient de
    la variable `openproject_project` posée sur le host par `ops host create`.
    """

    host: str
    service: str
    state: str
    output: str
    project_identifier: str

    @property
    def state_key(self) -> str:
        """Clé de l'alerte dans le fichier d'état : « host!service »."""
        return f"{self.host}!{self.service}"

    @property
    def probe_label(self) -> str:
        """Nom lisible de la sonde en échec (le contrôle du host s'il n'y a pas de service)."""
        return self.service or "contrôle du host"


def get_alert_state_path() -> Path:
    """Chemin du fichier d'état (un chemin relatif part de la racine du repo)."""
    return REPOSITORY_ROOT / load_settings().alert_state_file


def load_open_alert_tasks() -> dict[str, int]:
    """Lit les tâches de panne ouvertes : {clé « host!service » : id de tâche}."""
    state_path = get_alert_state_path()
    if not state_path.exists():
        return {}
    return json.loads(state_path.read_text())


def save_open_alert_tasks(open_alert_tasks: dict[str, int]) -> None:
    """Écrit le fichier d'état. Effet de bord : écriture disque.

    Écriture dans un fichier temporaire puis renommage : le renommage est
    atomique, un arrêt brutal ne laisse jamais un fichier à moitié écrit.
    """
    state_path = get_alert_state_path()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = state_path.with_suffix(".tmp")
    temporary_path.write_text(json.dumps(open_alert_tasks, indent=2))
    os.replace(temporary_path, state_path)
