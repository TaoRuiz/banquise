"""Connecteur Passbolt : via la CLI officielle go-passbolt-cli.

L'API Passbolt exige une authentification GPG et chiffre les secrets côté
client : plutôt que de réécrire ce protocole, ops délègue à `passbolt`
(installée dans le conteneur ansible) et lit sa sortie JSON.
"""

import json
import os
import subprocess

from ops.config import REPOSITORY_ROOT, load_settings


class PassboltCliError(Exception):
    """La commande `passbolt` a échoué (serveur injoignable, clé refusée…)."""


def build_cli_environment() -> dict[str, str]:
    """Prépare l'environnement de la commande `passbolt`.

    go-passbolt-cli lit ses options dans des variables d'environnement au nom
    de l'option en majuscules, sans préfixe. Les secrets (clé privée, phrase
    de passe) passent donc par l'environnement du sous-processus, jamais par
    ses arguments, qui seraient visibles dans la liste des processus.
    L'option « fichier de clé » n'étant pas lue depuis l'environnement, on y
    met directement le contenu de la clé.
    """
    settings = load_settings()
    private_key_path = REPOSITORY_ROOT / settings.passbolt_user_private_key_file
    return {
        **os.environ,
        "SERVERADDRESS": settings.passbolt_url,
        "USERPRIVATEKEY": private_key_path.read_text(),
        "USERPASSWORD": settings.passbolt_user_password.get_secret_value(),
        # Le compte d'ops n'a pas de double authentification.
        "MFAMODE": "none",
    }


def run_passbolt_cli(*arguments: str) -> object:
    """Exécute `passbolt <arguments> --json` et renvoie le JSON décodé.

    Lève `PassboltCliError` avec le message d'erreur de la CLI si la commande
    échoue.
    """
    completed_process = subprocess.run(
        ["passbolt", *arguments, "--json"],
        env=build_cli_environment(),
        capture_output=True,
        text=True,
        timeout=120,
    )
    if completed_process.returncode != 0:
        raise PassboltCliError(completed_process.stderr.strip())
    return json.loads(completed_process.stdout)


def ping() -> str:
    """Vérifie l'authentification GPG en listant les utilisateurs visibles.

    Lève `PassboltCliError` si le serveur est injoignable ou la clé refusée.
    """
    users = run_passbolt_cli("list", "user")
    return f"authentifié, {len(users)} utilisateurs visibles"
