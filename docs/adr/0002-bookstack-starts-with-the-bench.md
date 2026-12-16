# 0002 : BookStack démarre avec le banc

- **Statut** : Acceptée (2026-12-14)

## Contexte

Le brief plaçait BookStack dans un profil compose optionnel (`--profile wf2`),
utile seulement pour le WF 2.

## Décision

BookStack (+ sa MariaDB) fait partie des briques de base et démarre toujours
avec le banc.

## Conséquences

- Un seul `docker compose up` pour tout le banc, pas de profil à retenir.
- Environ 300 Mo de RAM en plus en permanence.
- BookStack reste disponible comme alternative pour la fiche client (voir 0008).
