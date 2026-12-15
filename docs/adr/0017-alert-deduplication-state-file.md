# 0017 : Anti-doublon des pannes par fichier d'état

- **Statut** : Acceptée (2026-12-15)

## Contexte

Tant qu'une panne dure, Icinga renvoie la notification à intervalle
régulier. Une panne ne doit créer qu'une seule tâche OpenProject (WF 3).
Le brief proposait un fichier d'état JSON ou une variable Icinga.

## Décision

- Fichier JSON `{ "host!service": id de tâche }` (service vide pour une
  alerte de host), écrit de façon atomique (fichier temporaire puis
  renommage).
- Clé ajoutée après la création réussie de la tâche, retirée au retour à
  la normale (après le commentaire) : une nouvelle panne ouvre une
  nouvelle tâche.
- Banc : fichier dans le volume `ops-webhook-state`
  (`ALERT_STATE_FILE`), pas dans le repo.
- Notifications traitées une par une par le webhook : deux notifications
  simultanées de la même panne ne peuvent pas créer deux tâches.

Plutôt qu'une variable Icinga : pas d'écriture dans la config des hosts
(gérée par Director), et rien à redéployer.

## Conséquences

- Perdre le fichier fait recréer une tâche au prochain rappel d'une panne
  en cours, sans autre dégât.
- Pas de `--dry-run` sur ces actions : seul le webhook les appelle.
