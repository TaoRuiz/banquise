"""Connecteur Passbolt : API REST, authentification JWT et chiffrement OpenPGP.

Passbolt ne voit jamais un secret en clair : c'est au client de chiffrer.
Ce module le fait lui-même, avec python-gnupg (qui pilote le binaire gpg) :
  - connexion : challenge JSON chiffré pour la clé du serveur et signé par la
    clé d'ops ; le serveur répond par un challenge chiffré pour ops, qui
    contient le jeton d'accès JWT ;
  - ressources (format v5, le seul autorisé sur l'instance) : métadonnées
    (nom, identifiant, URL) chiffrées pour la clé de métadonnées partagée de
    l'instance, mot de passe chiffré pour la clé d'ops. Tout est signé par ops.

Les clés sont importées dans un trousseau GPG temporaire, supprimé à la fin
de chaque session. Aucun secret ne passe en argument d'une commande.
"""

import json
import subprocess
import tempfile
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

import gnupg
import httpx

from ops.config import REPOSITORY_ROOT, load_settings

# Version du protocole de connexion JWT attendue par le serveur.
JWT_LOGIN_PROTOCOL_VERSION = "1.0.0"
# Durée de validité du jeton de vérification envoyé dans le challenge.
VERIFY_TOKEN_LIFETIME_SECONDS = 120
RESOURCE_TYPE_SLUG = "v5-default"


class PassboltError(Exception):
    """Échec côté Passbolt : connexion refusée, chiffrement impossible…"""


class PassboltSession:
    """Session authentifiée : client HTTP porteur du jeton JWT et trousseau GPG.

    S'obtient avec `open_session()`, qui gère la connexion et le nettoyage.
    """

    def __init__(self, http_client: httpx.Client, gpg: gnupg.GPG, user_key_passphrase: str) -> None:
        self.http_client = http_client
        self.gpg = gpg
        self.user_key_passphrase = user_key_passphrase
        self.user_key_fingerprint = ""

    def import_user_private_key(self, armored_private_key: str) -> None:
        """Importe la clé privée d'ops et retient son empreinte (clé de signature)."""
        import_result = self.gpg.import_keys(armored_private_key, passphrase=self.user_key_passphrase)
        if not import_result.fingerprints:
            raise PassboltError("Import de la clé privée d'ops impossible.")
        self.user_key_fingerprint = import_result.fingerprints[0]

    def import_public_key(self, armored_public_key: str) -> str:
        """Importe une clé publique (serveur, métadonnées…) et renvoie son empreinte."""
        import_result = self.gpg.import_keys(armored_public_key)
        if not import_result.fingerprints:
            raise PassboltError("Import d'une clé publique Passbolt impossible.")
        return import_result.fingerprints[0]

    def encrypt_and_sign(self, plaintext: str, recipient_fingerprint: str) -> str:
        """Chiffre pour le destinataire, signe avec la clé d'ops, renvoie le message armuré.

        `always_trust` : les clés viennent du serveur Passbolt lui-même et le
        trousseau est jetable, il n'y a pas de toile de confiance à gérer.
        Le « ! » après l'empreinte force la signature par la clé principale :
        Passbolt la vérifie avec l'empreinte principale du compte, alors que
        gpg choisirait sinon une sous-clé capable de signer si elle existe.
        """
        encryption_result = self.gpg.encrypt(
            plaintext,
            recipients=[recipient_fingerprint],
            sign=f"{self.user_key_fingerprint}!",
            passphrase=self.user_key_passphrase,
            always_trust=True,
            armor=True,
        )
        if not encryption_result.ok:
            # Cause la plus fréquente : mauvaise phrase de passe, la signature échoue.
            raise PassboltError(
                f"Chiffrement ou signature impossible, vérifier PASSBOLT_USER_PASSWORD ({encryption_result.status})"
            )
        return str(encryption_result)

    def decrypt_signed_by(self, armored_message: str, expected_signer_fingerprint: str) -> str:
        """Déchiffre un message pour ops et vérifie qu'il est signé par la clé attendue."""
        decryption_result = self.gpg.decrypt(
            armored_message, passphrase=self.user_key_passphrase, always_trust=True
        )
        if not decryption_result.ok:
            raise PassboltError(f"Déchiffrement impossible : {decryption_result.status}")
        if decryption_result.fingerprint != expected_signer_fingerprint:
            raise PassboltError("Réponse de Passbolt non signée par la clé du serveur.")
        return str(decryption_result)

    def decrypt(self, armored_message: str) -> str:
        """Déchiffre un message pour ops (ou pour une clé importée), sans contrôle du signataire.

        Sert aux métadonnées des ressources, signées par l'utilisateur qui les
        a écrites, quel qu'il soit.
        """
        decryption_result = self.gpg.decrypt(
            armored_message, passphrase=self.user_key_passphrase, always_trust=True
        )
        if not decryption_result.ok:
            raise PassboltError(f"Déchiffrement impossible : {decryption_result.status}")
        return str(decryption_result)

    def get_body(self, path: str, params: dict[str, Any] | None = None) -> Any:
        """GET sur l'API, renvoie le champ « body » de l'enveloppe Passbolt."""
        response = self.http_client.get(path, params=params)
        response.raise_for_status()
        return response.json()["body"]

    def put_body(self, path: str, payload: dict[str, Any]) -> Any:
        """PUT JSON sur l'API, renvoie le champ « body » de l'enveloppe Passbolt."""
        response = self.http_client.put(path, json=payload)
        response.raise_for_status()
        return response.json()["body"]

    def post_body(self, path: str, payload: dict[str, Any]) -> Any:
        """POST JSON sur l'API, renvoie le champ « body » de l'enveloppe Passbolt."""
        response = self.http_client.post(path, json=payload)
        response.raise_for_status()
        return response.json()["body"]


@contextmanager
def open_session() -> Iterator[PassboltSession]:
    """Ouvre une session Passbolt authentifiée, nettoyée en sortie de bloc.

    Effets de bord : appels HTTP de connexion, trousseau GPG temporaire
    (supprimé à la fin, agent GPG compris).
    Lève `PassboltError` ou `httpx.HTTPError` si la connexion échoue.
    """
    settings = load_settings()
    private_key_path = REPOSITORY_ROOT / settings.passbolt_user_private_key_file
    with (
        tempfile.TemporaryDirectory() as gnupg_home,
        httpx.Client(base_url=settings.passbolt_url, headers={"Accept": "application/json"}, timeout=30) as http_client,
    ):
        session = PassboltSession(
            http_client, gnupg.GPG(gnupghome=gnupg_home), settings.passbolt_user_password.get_secret_value()
        )
        try:
            session.import_user_private_key(private_key_path.read_text())
            log_in(session)
            yield session
        finally:
            # gpg lance un agent qui garde des sockets dans le trousseau
            # temporaire : on l'arrête avant la suppression du dossier.
            subprocess.run(["gpgconf", "--homedir", gnupg_home, "--kill", "all"], check=False)


def log_in(session: PassboltSession) -> None:
    """Connexion JWT : échange de challenges chiffrés, puis pose du jeton d'accès.

    Le serveur vérifie que le challenge porte son domaine public exact et un
    jeton de vérification encore valide ; on vérifie en retour qu'il renvoie
    ce même jeton, signé par sa clé.
    """
    settings = load_settings()
    server_key = session.get_body("/auth/verify.json")
    server_fingerprint = session.import_public_key(server_key["keydata"])

    verify_token = str(uuid.uuid4())
    challenge = {
        "version": JWT_LOGIN_PROTOCOL_VERSION,
        "domain": settings.passbolt_public_url,
        "verify_token": verify_token,
        "verify_token_expiry": int(time.time()) + VERIFY_TOKEN_LIFETIME_SECONDS,
    }
    login_body = session.post_body(
        "/auth/jwt/login.json",
        {
            "user_id": settings.passbolt_user_id,
            "challenge": session.encrypt_and_sign(json.dumps(challenge), server_fingerprint),
        },
    )
    server_answer = json.loads(session.decrypt_signed_by(login_body["challenge"], server_fingerprint))
    if server_answer["verify_token"] != verify_token:
        raise PassboltError("Jeton de vérification différent dans la réponse de Passbolt.")
    session.http_client.headers["Authorization"] = f"Bearer {server_answer['access_token']}"


def find_resource_type_id(session: PassboltSession, slug: str) -> str:
    """Renvoie l'identifiant du type de ressource portant ce slug (ex. v5-default)."""
    for resource_type in session.get_body("/resource-types.json"):
        if resource_type["slug"] == slug:
            return resource_type["id"]
    raise PassboltError(f"Type de ressource « {slug} » introuvable.")


def find_shared_metadata_key(session: PassboltSession) -> dict[str, Any]:
    """Renvoie la clé de métadonnées partagée active de l'instance."""
    for metadata_key in session.get_body("/metadata/keys.json"):
        if not metadata_key.get("expired") and not metadata_key.get("deleted"):
            return metadata_key
    raise PassboltError("Aucune clé de métadonnées partagée active.")


def create_resource(
    session: PassboltSession,
    name: str,
    username: str,
    uri: str,
    password: str,
    folder_id: str | None = None,
) -> str:
    """Crée une ressource Passbolt (mot de passe) et renvoie son identifiant.

    Les métadonnées sont chiffrées pour la clé partagée de l'instance (les
    utilisateurs avec qui la ressource sera partagée pourront les lire), le
    mot de passe pour la clé d'ops. Effet de bord : écriture dans Passbolt.
    """
    resource_type_id = find_resource_type_id(session, RESOURCE_TYPE_SLUG)
    metadata_key = find_shared_metadata_key(session)
    metadata_key_fingerprint = session.import_public_key(metadata_key["armored_key"])

    metadata = {
        "object_type": "PASSBOLT_RESOURCE_METADATA",
        "resource_type_id": resource_type_id,
        "name": name,
        "username": username,
        "uris": [uri],
        "description": None,
    }
    secret = {"object_type": "PASSBOLT_SECRET_DATA", "password": password}
    created_resource = session.post_body(
        "/resources.json",
        {
            "resource_type_id": resource_type_id,
            "folder_parent_id": folder_id,
            "metadata": session.encrypt_and_sign(json.dumps(metadata), metadata_key_fingerprint),
            "metadata_key_id": metadata_key["id"],
            "metadata_key_type": "shared_key",
            "secrets": [{"data": session.encrypt_and_sign(json.dumps(secret), session.user_key_fingerprint)}],
        },
    )
    return created_resource["id"]


def find_folder_by_name(session: PassboltSession, name: str) -> dict[str, Any] | None:
    """Cherche un dossier visible par ops, par son nom exact (dossiers v4 : nom en clair)."""
    folders = session.get_body("/folders.json", params={"filter[search]": name})
    return next((folder for folder in folders if folder["name"] == name), None)


def create_folder(session: PassboltSession, name: str) -> dict[str, Any]:
    """Crée un dossier à la racine de l'espace d'ops. Effet de bord : écriture dans Passbolt."""
    return session.post_body("/folders.json", {"name": name, "folder_parent_id": None})


def move_folder(session: PassboltSession, folder_id: str, parent_folder_id: str) -> None:
    """Déplace un dossier (et son contenu) dans un autre dossier. Effet de bord : écriture dans Passbolt."""
    session.put_body(f"/move/folder/{folder_id}.json", {"folder_parent_id": parent_folder_id})


def find_user_with_public_key(session: PassboltSession, username: str) -> dict[str, Any]:
    """Renvoie l'utilisateur (avec sa clé publique) dont l'identifiant est `username`."""
    users = session.get_body("/users.json", params={"filter[search]": username, "contain[gpgkey]": 1})
    user = next((candidate for candidate in users if candidate["username"] == username), None)
    if user is None:
        raise PassboltError(f"Utilisateur Passbolt « {username} » introuvable.")
    return user


def share_folder_with_user(session: PassboltSession, folder_id: str, user_id: str) -> None:
    """Donne au compte `user_id` les droits de propriétaire sur le dossier.

    Type de permission Passbolt : 1 = lecture, 7 = modification, 15 = propriétaire.
    Effet de bord : écriture dans Passbolt.
    """
    session.put_body(
        f"/share/folder/{folder_id}.json",
        {"permissions": [{"is_new": True, "aro": "User", "aro_foreign_key": user_id, "type": 15}]},
    )


def share_resource_with_user(
    session: PassboltSession, resource_id: str, user: dict[str, Any], password: str
) -> None:
    """Partage une ressource avec un utilisateur, propriétaire comme ops.

    Le secret doit être rechiffré pour la clé publique du destinataire : c'est
    pourquoi le partage se fait à la création, tant que le mot de passe est
    connu. Effet de bord : écriture dans Passbolt.
    """
    recipient_fingerprint = session.import_public_key(user["gpgkey"]["armored_key"])
    secret = {"object_type": "PASSBOLT_SECRET_DATA", "password": password}
    session.put_body(
        f"/share/resource/{resource_id}.json",
        {
            "permissions": [{"is_new": True, "aro": "User", "aro_foreign_key": user["id"], "type": 15}],
            "secrets": [{"user_id": user["id"], "data": session.encrypt_and_sign(json.dumps(secret), recipient_fingerprint)}],
        },
    )


def import_shared_metadata_private_key(session: PassboltSession) -> None:
    """Importe la clé privée de métadonnées partagée, reçue chiffrée pour ops.

    Sans elle, ops ne peut pas lire le nom des ressources (métadonnées v5
    chiffrées), donc pas vérifier qu'un secret existe déjà.
    """
    metadata_keys = session.get_body("/metadata/keys.json", params={"contain[metadata_private_keys]": 1})
    for metadata_key in metadata_keys:
        for private_key in metadata_key.get("metadata_private_keys") or []:
            private_key_data = json.loads(session.decrypt(private_key["data"]))
            session.gpg.import_keys(private_key_data["armored_key"])
            return
    raise PassboltError("La clé privée de métadonnées n'est pas partagée avec ops.")


def list_resource_names_in_folder(session: PassboltSession, folder_id: str) -> list[str]:
    """Renvoie le nom (déchiffré) de chaque ressource du dossier.

    Nécessite `import_shared_metadata_private_key()` au préalable.
    """
    resources = session.get_body("/resources.json", params={"filter[has-parent]": folder_id})
    return [json.loads(session.decrypt(resource["metadata"]))["name"] for resource in resources]


def build_folder_link(folder_id: str) -> str:
    """Lien public vers un dossier Passbolt, à écrire dans les autres outils."""
    return f"{load_settings().passbolt_public_url}/app/folders/view/{folder_id}"


def ping() -> str:
    """Vérifie la connexion JWT en lisant le compte connecté.

    Lève `PassboltError` ou `httpx.HTTPError` si la connexion échoue.
    """
    with open_session() as session:
        current_user = session.get_body("/users/me.json")
        return f"connecté en tant que « {current_user['username']} »"
