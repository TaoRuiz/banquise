#!/bin/sh
# Démarrage du conteneur Icinga 2 du banc de démo.
#
# L'image officielle prépare /data puis exécute cette commande. Avant de lancer
# le démon, on (ré)écrit les deux réglages propres à la démo, à chaque démarrage
# pour qu'une modification de demo/.env soit prise en compte :
#   - l'utilisateur d'API utilisé par Icinga Web 2 et Director ;
#   - la connexion d'Icinga 2 au Redis d'Icinga DB.
set -eu

ICINGA2_CONFIG_DIR=/data/etc/icinga2

# Utilisateur d'API : le mot de passe vient de l'environnement, il n'est
# jamais écrit dans le repo.
cat > "$ICINGA2_CONFIG_DIR/conf.d/api-users.conf" <<EOF
object ApiUser "icingaweb" {
  password = "$ICINGA_API_PASSWORD"
  permissions = [ "*" ]
}
EOF

# Icinga 2 publie l'état des hosts et services dans Redis ; le démon Icinga DB
# les recopie ensuite dans la base lue par Icinga Web 2.
cat > "$ICINGA2_CONFIG_DIR/features-available/icingadb.conf" <<EOF
object IcingaDB "icingadb" {
  host = "icingadb-redis"
  port = 6379
}
EOF
icinga2 feature enable icingadb

exec icinga2 daemon
