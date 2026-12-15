#!/bin/sh
# Commande de notification Icinga → webhook ops (WF 3).
#
# Icinga lance ce script à chaque notification (panne, rappel, retour à la
# normale) avec les infos de l'alerte en variables d'environnement (voir
# ops-notifications.conf). Il les envoie au webhook, qui ouvre ou commente
# la tâche OpenProject.
#
# Le conteneur Icinga n'a pas jq : le corps est envoyé en formulaire
# (--data-urlencode encode proprement les messages avec espaces ou accents).
set -eu

# Le jeton passe par l'entrée standard de curl (-H @-), jamais en argument :
# il n'apparaît pas dans la liste des processus du conteneur.
printf 'Authorization: Bearer %s\n' "$OPS_WEBHOOK_TOKEN" | curl --silent --show-error --fail-with-body \
  --max-time 30 \
  --header @- \
  --data-urlencode "notification_type=$NOTIFICATION_TYPE" \
  --data-urlencode "host=$HOST_NAME" \
  --data-urlencode "service=${SERVICE_NAME:-}" \
  --data-urlencode "state=$ALERT_STATE" \
  --data-urlencode "output=$ALERT_OUTPUT" \
  --data-urlencode "project=$OPENPROJECT_PROJECT" \
  "$OPS_WEBHOOK_URL"
