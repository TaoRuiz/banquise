# 0007 : ops appelle les outils par leur nom de service

- **Statut** : Acceptée (2026-12-15)

## Contexte

ops tourne dans le conteneur `ansible` (voir 0001) : `localhost:<port>` y
désigne le conteneur lui-même, pas les outils.

## Décision

Les URL de `.env` utilisent les noms de service du réseau compose
(`http://openproject`, `http://netbox:8080`…). OpenProject refusait ces
appels (400, protection contre l'usurpation d'hôte) : le nom `openproject` est
ajouté via `OPENPROJECT_ADDITIONAL__HOST__NAMES`.

## Conséquences

- Les liens montrés aux humains doivent utiliser les URL publiques (ex.
  `PASSBOLT_PUBLIC_URL`), pas les noms de service.
