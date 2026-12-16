# 0008 : La fiche client est la description du projet OpenProject

- **Statut** : Acceptée (2026-12-15)

## Contexte

Le brief prévoyait une page wiki OpenProject par client (risque n° 1). La
spécification de l'API v3 de l'instance ne permet que de **lire** une page
wiki (`GET /api/v3/wiki_pages/{id}`, plus l'ajout de pièces jointes).

## Décision

La fiche client est la description du projet :
`PATCH /api/v3/projects/{id}` avec `{"description": {"raw": "<markdown>"}}`.
Testé : 200, Markdown (tableaux, liens) rendu en HTML sur la page d'accueil
du projet.

## Conséquences

- Tout reste dans OpenProject, au même endroit que les tâches.
- Une seule fiche par projet ; BookStack reste possible pour une page séparée.
