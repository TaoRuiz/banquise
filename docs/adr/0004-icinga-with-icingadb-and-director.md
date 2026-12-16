# 0004 : Icinga en Docker avec Icinga DB et Director

- **Statut** : Acceptée (2026-12-14)

## Contexte

Le POC ne supervise pas une vraie infra, mais doit créer des hosts par
l'API Director (WF 1), détecter une panne et lancer une notification (WF 3),
et la montrer à l'écran. L'ancien backend IDO d'Icinga Web 2 est obsolète.

## Décision

Images officielles Icinga : `icinga2` (maître + API), `icingadb` +
`icingadb-redis`, une MariaDB `icinga-db` (bases icingadb, icingaweb,
director), `icingaweb2` (modules Icinga DB Web et Director, configurés par
variables d'environnement) et `director-init` (migrations, kickstart, premier
déploiement, une seule fois). Pas de démon Director. Un seul utilisateur
d'API Icinga 2 (`icingaweb`) pour Icinga Web 2 et Director.

## Conséquences

- Icinga DB (≈ 50 Mo) est gardé pour voir l'état des hosts et la panne passer
  au rouge, et pour que le lien Icinga d'une tâche pointe vers une page d'état.
- Le démon Director n'est pas nécessaire pour créer des hosts et déployer ;
  à ajouter si on utilise un jour les tâches planifiées de Director.
