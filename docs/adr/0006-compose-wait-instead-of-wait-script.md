# 0006 : `docker compose up --wait` au lieu d'un script d'attente

- **Statut** : Acceptée (2026-12-14)

## Contexte

Le brief demandait un script d'attente du démarrage complet, car OpenProject
et NetBox mettent plusieurs minutes à démarrer la première fois.

## Décision

Pas de script : chaque service a un healthcheck, et
`docker compose up -d --build --wait` rend la main quand tout est `healthy`
(ou échoue si un service ne démarre pas).

## Conséquences

- Rien à maintenir ; les `start_period` des healthchecks d'OpenProject et de
  NetBox sont larges (300 s) pour le premier démarrage.
