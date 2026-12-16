#!/bin/sh
# Provoque (ou termine) une panne simulée sur un host du banc de démo (WF 3).
#
# Utilisation (depuis demo/) :
#   ./simulate-outage.sh vm-web-fd01            # panne : le host passe DOWN
#   ./simulate-outage.sh vm-web-fd01 --recover  # retour à la normale : UP
#
# Les VM du banc sont simulées et leur contrôle « dummy » répond toujours OK
# (ADR 0014). Pour la panne, on coupe donc les contrôles actifs du host, puis
# on envoie à l'API Icinga 3 résultats DOWN : 3 = max_check_attempts, l'état
# devient « dur » et Icinga notifie le webhook ops. Tant que la panne dure,
# Icinga renvoie la notification chaque minute (anti-doublon à montrer).
set -eu

HOST_NAME=${1:?usage : $0 <host> [--recover]}
MODE=${2:-outage}
cd "$(dirname "$0")"

# Le nom finit dans un filtre JSON : on n'accepte que des caractères simples.
case "$HOST_NAME" in
  *[!A-Za-z0-9._-]*) echo "Nom de host invalide : $HOST_NAME" >&2; exit 2 ;;
esac

# Mot de passe de l'utilisateur d'API Icinga, lu dans demo/.env.
ICINGA_API_PASSWORD=$(grep '^ICINGA_API_PASSWORD=' .env | cut -d= -f2-)

# Appelle l'API Icinga 2 depuis le conteneur icinga2 (port 5665 non exposé).
# Les identifiants passent par l'entrée standard de curl (-K -), jamais en
# argument : ils n'apparaissent pas dans la liste des processus.
call_icinga_api() {
  api_path=$1
  json_body=$2
  printf 'user = "icingaweb:%s"\n' "$ICINGA_API_PASSWORD" \
    | docker compose exec -T icinga2 curl --silent --show-error --fail-with-body --insecure \
        --config - \
        --header 'Accept: application/json' \
        --data "$json_body" \
        "https://localhost:5665/v1/$api_path" >/dev/null
}

# Résultat de contrôle forcé : 0 = UP, 1 = DOWN.
send_check_result() {
  exit_status=$1
  plugin_output=$2
  call_icinga_api actions/process-check-result \
    "{\"type\": \"Host\", \"filter\": \"host.name == name\", \"filter_vars\": {\"name\": \"$HOST_NAME\"},
      \"exit_status\": $exit_status, \"plugin_output\": \"$plugin_output\"}"
}

if [ "$MODE" = "--recover" ]; then
  send_check_result 0 "OK - VM de nouveau joignable (fin de panne simulée)"
  # Les contrôles actifs reprennent : le dummy confirme l'état UP.
  call_icinga_api "objects/hosts/$HOST_NAME" '{"attrs": {"enable_active_checks": true}}'
  echo "Fin de panne simulée sur $HOST_NAME : host UP, le webhook commente la tâche."
  exit 0
fi

# Sans cela, le prochain contrôle actif (toujours OK) annulerait la panne.
call_icinga_api "objects/hosts/$HOST_NAME" '{"attrs": {"enable_active_checks": false}}'
for attempt in 1 2 3; do
  send_check_result 1 "CRITICAL - VM injoignable (panne simulée, contrôle $attempt/3)"
done
echo "Panne simulée sur $HOST_NAME : host DOWN, le webhook ouvre la tâche de panne."
