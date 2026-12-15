#!/usr/bin/env bash
# Crée les accès API utilisés par la CLI « ops » et les range dans le
# fichier .env à la racine du repo (non commité, modèle : .env.example).
#
# À lancer une fois, depuis l'hôte, quand le banc est démarré :
#   demo/create-api-tokens.sh
#
# Si .env n'existe pas, il est créé depuis .env.example (URL du banc).
# Idempotent : un accès déjà renseigné dans .env (valeur autre que
# « changeme ») n'est pas recréé. Pour en régénérer un, remettre sa valeur à
# « changeme » puis relancer le script.
# Les secrets ne sont jamais affichés : ils vont directement dans .env.
set -euo pipefail

DEMO_DIR="$(cd "$(dirname "$0")" && pwd)"
OPS_ENV_FILE="$DEMO_DIR/../.env"

# Mots de passe admin du banc (pour NetBox, le jeton s'obtient par login).
set -a
. "$DEMO_DIR/.env"
set +a

[ -f "$OPS_ENV_FILE" ] || cp "$DEMO_DIR/../.env.example" "$OPS_ENV_FILE"
chmod 600 "$OPS_ENV_FILE"

# Vrai si la variable a déjà une vraie valeur dans le .env d'ops.
is_token_already_stored() {
  grep -q "^$1=" "$OPS_ENV_FILE" && ! grep -q "^$1=changeme$" "$OPS_ENV_FILE"
}

# Écrit « NOM=valeur » dans le .env d'ops, en remplaçant l'éventuelle ligne
# existante (« changeme »), sans rien afficher de la valeur.
store_token() {
  local variable_name="$1" token_value="$2"
  if [ -z "$token_value" ]; then
    echo "Échec : valeur vide pour $variable_name" >&2
    exit 1
  fi
  sed -i "/^$variable_name=/d" "$OPS_ENV_FILE"
  echo "$variable_name=$token_value" >> "$OPS_ENV_FILE"
  echo "$variable_name enregistré dans .env"
}

# Exécute une commande dans un conteneur du banc.
run_in_service() {
  docker compose --project-directory "$DEMO_DIR" exec -T "$@"
}

# OpenProject : jeton d'API de l'utilisateur admin, créé dans la console Rails.
# La console affiche aussi des logs : le jeton est repéré par son préfixe.
create_openproject_token() {
  run_in_service openproject bash -c 'cd /app && bundle exec rails runner "
    admin = User.find_by!(login: %q(admin))
    puts %Q(TOKEN=#{Token::API.create!(user: admin, token_name: %q(ops)).plain_value})
  "' 2>/dev/null | sed -n 's/^TOKEN=//p'
}

# NetBox : l'API « provision » échange identifiant et mot de passe contre un
# jeton. Format v2 attendu dans l'en-tête Authorization : nbt_<clé>.<secret>.
create_netbox_token() {
  python3 -c 'import json, os; print(json.dumps({
      "username": "admin",
      "password": os.environ["NETBOX_ADMIN_PASSWORD"],
      "description": "ops"}))' \
    | curl -sf -X POST http://localhost:8000/api/users/tokens/provision/ \
        -H 'Content-Type: application/json' -H 'Accept: application/json' --data @- \
    | python3 -c 'import json, sys; t = json.load(sys.stdin); print("nbt_" + t["key"] + "." + t["token"])'
}

# BookStack : pas de commande dédiée, le jeton est créé dans la console
# Laravel pour le compte admin. Format attendu par l'API : <id>:<secret>.
create_bookstack_token() {
  run_in_service bookstack php /app/www/artisan tinker --execute='
    $secret = Illuminate\Support\Str::random(32);
    $token = new BookStack\Api\ApiToken(["name" => "ops", "expires_at" => "2099-12-31"]);
    $token->token_id = Illuminate\Support\Str::random(32);
    $token->secret = Illuminate\Support\Facades\Hash::make($secret);
    $token->user_id = BookStack\Users\Models\User::where("email", "admin@admin.com")->firstOrFail()->id;
    $token->save();
    echo "TOKEN=" . $token->token_id . ":" . $secret . PHP_EOL;
  ' 2>/dev/null | sed -n 's/^TOKEN=//p'
}

is_token_already_stored OPENPROJECT_API_TOKEN || store_token OPENPROJECT_API_TOKEN "$(create_openproject_token)"
is_token_already_stored NETBOX_API_TOKEN || store_token NETBOX_API_TOKEN "$(create_netbox_token)"
is_token_already_stored BOOKSTACK_API_TOKEN || store_token BOOKSTACK_API_TOKEN "$(create_bookstack_token)"
# Director n'a pas de jeton : ops utilise le compte icingaadmin d'Icinga Web 2.
is_token_already_stored ICINGA_DIRECTOR_PASSWORD || store_token ICINGA_DIRECTOR_PASSWORD "$ICINGAWEB_ADMIN_PASSWORD"
