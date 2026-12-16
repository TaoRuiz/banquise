"""Lecture de la configuration d'ops : URL des outils et jetons d'API.

Les valeurs viennent des variables d'environnement ou, à défaut, du fichier
.env à la racine du repo (non commité, modèle : .env.example). Aucun secret
n'est jamais passé en argument de la CLI.
"""

from functools import cache
from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

REPOSITORY_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Configuration complète d'ops.

    Chaque attribut correspond à une variable d'environnement du même nom en
    majuscules (ex. `openproject_url` ↔ `OPENPROJECT_URL`). Les secrets sont
    typés `SecretStr` : ils s'affichent masqués (`**********`) dans les logs
    et les messages d'erreur, et ne sont lus qu'au moment de l'appel HTTP.
    """

    model_config = SettingsConfigDict(env_file=REPOSITORY_ROOT / ".env", extra="ignore")

    openproject_url: str
    # URL publique (navigateur), pour les liens vers les tâches.
    openproject_public_url: str
    openproject_api_token: SecretStr

    netbox_url: str
    # URL publique (navigateur), pour les liens écrits dans la fiche client.
    netbox_public_url: str
    netbox_api_token: SecretStr
    # Cluster où sont rangées les VM créées par ops.
    netbox_cluster: str

    bookstack_url: str
    # URL publique (navigateur), pour les liens vers les pages de doc : l'API
    # ne renvoie pas l'URL des pages.
    bookstack_public_url: str
    bookstack_api_token: SecretStr

    # Compte Passbolt d'ops : identifiant (exigé par la connexion JWT), clé
    # privée GPG (chemin relatif à la racine du repo) et phrase de passe.
    passbolt_url: str
    # URL publique de Passbolt (celle du navigateur) : le serveur exige ce
    # domaine exact dans le challenge de connexion, et les liens Passbolt
    # écrits dans les autres outils doivent l'utiliser.
    passbolt_public_url: str
    passbolt_user_id: str
    passbolt_user_private_key_file: Path
    passbolt_user_password: SecretStr
    # Compte humain (admin sys) avec qui ops partage les secrets des clients :
    # sans partage, seul le compte d'ops pourrait les lire.
    passbolt_share_with_username: str

    # Director s'appelle via Icinga Web 2, avec un compte de l'interface web.
    icinga_director_url: str
    icinga_director_user: str
    icinga_director_password: SecretStr
    # URL publique d'Icinga Web 2, pour les liens vers l'état d'un host.
    icinga_web_public_url: str

    # WF 3 : login OpenProject de la personne à qui sont assignées les tâches
    # de panne (l'admin sys d'astreinte).
    alert_assignee_login: str
    # WF 3 : fichier d'état anti-doublon (clé « host!service » → id de la
    # tâche ouverte). Chemin relatif à la racine du repo ou absolu ; le
    # service compose ops-webhook le place dans un volume dédié.
    alert_state_file: Path = Path("state/alert_tasks.json")
    # WF 3 : jeton partagé entre la commande de notification d'Icinga et le
    # webhook. Fourni uniquement au service ops-webhook (par le compose) : vide
    # partout ailleurs, et un webhook sans jeton refuse toutes les alertes.
    ops_webhook_token: SecretStr = SecretStr("")


@cache
def load_settings() -> Settings:
    """Charge la configuration une seule fois par exécution.

    Lève une erreur de validation pydantic si une variable obligatoire manque.
    """
    return Settings()
