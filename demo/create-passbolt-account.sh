#!/usr/bin/env bash
# Crée et active le compte Passbolt utilisé par la CLI « ops », sans navigateur.
#
# À lancer une fois, depuis l'hôte, quand le banc est démarré et que .env
# existe (demo/create-api-tokens.sh) :
#   demo/create-passbolt-account.sh
#
# Étapes :
#   1. inscription du compte ops@example.com (CLI du serveur Passbolt) ;
#   2. génération de sa clé GPG dans le conteneur ansible, protégée par une
#      phrase de passe aléatoire ;
#   3. activation du compte par l'API de setup (ce que fait normalement
#      l'extension du navigateur) avec la clé publique ;
#   4. clé privée rangée dans .passbolt/ (non commité), phrase de passe dans .env.
#
# Idempotent : ne fait rien si la clé et la phrase de passe existent déjà.
# Aucun secret n'est affiché ni passé en argument d'une commande.
set -euo pipefail

DEMO_DIR="$(cd "$(dirname "$0")" && pwd)"
REPOSITORY_DIR="$(cd "$DEMO_DIR/.." && pwd)"
OPS_ENV_FILE="$REPOSITORY_DIR/.env"
PRIVATE_KEY_RELATIVE_PATH=".passbolt/ops-private.asc"
OPS_PASSBOLT_EMAIL="ops@example.com"

run_in_service() {
  docker compose --project-directory "$DEMO_DIR" exec -T "$@"
}

is_account_already_created() {
  [ -f "$REPOSITORY_DIR/$PRIVATE_KEY_RELATIVE_PATH" ] \
    && grep -q "^PASSBOLT_USER_PASSWORD=" "$OPS_ENV_FILE" \
    && ! grep -q "^PASSBOLT_USER_PASSWORD=changeme$" "$OPS_ENV_FILE"
}

if is_account_already_created; then
  echo "Compte Passbolt d'ops déjà créé : rien à faire."
  exit 0
fi

# 1. Inscription : la commande affiche un lien /setup/start/<id utilisateur>/<jeton>.
setup_url=$(run_in_service passbolt su -m -c \
  "/usr/share/php/passbolt/bin/cake passbolt register_user -u $OPS_PASSBOLT_EMAIL -f Ops -l Automate -r user" \
  -s /bin/sh www-data | grep -o 'http[^ ]*/setup/start/[^ ]*')
user_id=$(echo "$setup_url" | awk -F/ '{print $(NF-1)}')
registration_token=$(echo "$setup_url" | awk -F/ '{print $NF}')
echo "Compte $OPS_PASSBOLT_EMAIL inscrit."

# 2. Clé GPG RSA 3072 : la clé principale signe, la sous-clé ne sert qu'au
#    chiffrement (exigé par Passbolt), générée dans un trousseau temporaire. La clé privée est écrite dans le
#    repo monté, puis rendue à l'utilisateur de l'hôte (le conteneur tourne en
#    root) ; la clé publique sort sur la sortie standard.
key_passphrase=$(openssl rand -hex 32)
public_key=$(run_in_service -e KEY_PASSPHRASE="$key_passphrase" -e HOST_UID="$(id -u)" -e HOST_GID="$(id -g)" \
  ansible bash -ec '
    export GNUPGHOME=$(mktemp -d)
    gpg --batch --gen-key 2>/dev/null <<EOF
Key-Type: RSA
Key-Length: 3072
Subkey-Type: RSA
Subkey-Length: 3072
Subkey-Usage: encrypt
Name-Real: Ops Automate
Name-Email: '"$OPS_PASSBOLT_EMAIL"'
Expire-Date: 0
Passphrase: $KEY_PASSPHRASE
%commit
EOF
    mkdir -p /workspace/.passbolt
    gpg --batch --pinentry-mode loopback --passphrase-fd 0 --armor \
      --export-secret-keys '"$OPS_PASSBOLT_EMAIL"' \
      > /workspace/'"$PRIVATE_KEY_RELATIVE_PATH"' <<<"$KEY_PASSPHRASE"
    chmod 700 /workspace/.passbolt
    chmod 600 /workspace/'"$PRIVATE_KEY_RELATIVE_PATH"'
    chown -R "$HOST_UID:$HOST_GID" /workspace/.passbolt
    gpg --armor --export '"$OPS_PASSBOLT_EMAIL"'
    rm -rf "$GNUPGHOME"
  ')
echo "Clé GPG générée, clé privée dans $PRIVATE_KEY_RELATIVE_PATH."

# 3. Activation du compte par l'API de setup.
REGISTRATION_TOKEN="$registration_token" PUBLIC_KEY="$public_key" python3 -c '
import json, os
print(json.dumps({
    "authentication_token": {"token": os.environ["REGISTRATION_TOKEN"]},
    "gpgkey": {"armored_key": os.environ["PUBLIC_KEY"]},
}))' | curl -sf -X POST "http://localhost:8082/setup/complete/$user_id.json" \
        -H 'Content-Type: application/json' -H 'Accept: application/json' --data @- >/dev/null
echo "Compte $OPS_PASSBOLT_EMAIL activé."

# 4. Identifiant du compte et phrase de passe de la clé dans .env
#    (remplacent les « changeme »).
sed -i "/^PASSBOLT_USER_ID=/d; /^PASSBOLT_USER_PASSWORD=/d" "$OPS_ENV_FILE"
echo "PASSBOLT_USER_ID=$user_id" >> "$OPS_ENV_FILE"
echo "PASSBOLT_USER_PASSWORD=$key_passphrase" >> "$OPS_ENV_FILE"
echo "PASSBOLT_USER_ID et PASSBOLT_USER_PASSWORD enregistrés dans .env"
