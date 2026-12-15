# 0010 : Le webhook tourne dans un service compose dédié

- **Statut** : Acceptée, réalisée à l'étape 5 (2026-12-15) : service `ops-webhook`, port 8000, non exposé sur l'hôte

## Contexte

La commande de notification d'Icinga doit joindre le webhook ops (risque
n° 4). Test : `icinga2` (qui a `curl`) joint un service HTTP du conteneur
`ansible` par son nom de service (200).

## Décision

Le webhook tournera dans un service compose `ops-webhook` (même image que
`ansible`), appelé par `curl http://ops-webhook:<port>/…` depuis la commande
de notification.

## Conséquences

- Le webhook reste démarré indépendamment des sessions dans le conteneur
  `ansible`.
