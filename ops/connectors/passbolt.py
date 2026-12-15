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

    def get_body(self, path: str) -> Any:
        """GET sur l'API, renvoie le champ « body » de l'enveloppe Passbolt."""
        response = self.http_client.get(path)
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


def ping() -> str:
    """Vérifie la connexion JWT en lisant le compte connecté.

    Lève `PassboltError` ou `httpx.HTTPError` si la connexion échoue.
    """
    with open_session() as session:
        current_user = session.get_body("/users/me.json")
        return f"connecté en tant que « {current_user['username']} »"
