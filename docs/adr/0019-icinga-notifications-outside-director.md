# 0019 : Notifications Icinga vers ops définies hors Director

- **Statut** : Acceptée (2026-12-15)

## Contexte

Les hosts des clients sont créés par ops via Director. La notification
vers le webhook se règle une seule fois, pour tous ces hosts.

## Décision

- Fichier `demo/icinga/ops-notifications.conf` monté dans `conf.d` : un
  utilisateur technique `ops`, la commande `ops-webhook`
  (`notify-ops.sh`), et une règle `apply Notification` sur tout host qui a
  la variable `openproject_project` (posée par `ops host create`).
- Types Problem et Recovery, états Up et Down, rappel toutes les minutes
  (pour montrer l'anti-doublon pendant la démo).
- Alertes de host seulement : les VM simulées n'ont pas de service. Le
  webhook accepte déjà un champ `service` pour la suite.

## Conséquences

- Aucun déploiement Director pour activer le WF 3 sur un nouveau client.
- En production, le rappel serait plus espacé (30 min par défaut).
