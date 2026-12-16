# 0028 : Contrat de `ops task update` (WF 2, cas 1 et 2)

- **Statut** : Acceptée (2026-12-16)

## Contexte

Le brief demande d'exposer en CLI la mise à jour d'une tâche, pour qu'un dev
assisté de Claude Code renseigne la tâche et le temps après validation.
`ops task close` existe déjà, mais clôture toujours.

## Décision

`ops task update <projet> <n°> --comment … [--spent-hours … --assignee …]
[--status …] [--dry-run]` :

- commentaire obligatoire ;
- temps optionnel, toujours avec l'assigné ;
- statut optionnel, donné par son nom exact ; omis, la tâche garde le sien ;
- une tâche d'un autre client est refusée ;
- idempotence : si la tâche porte déjà ce commentaire exact, rien n'est
  écrit, donc le temps n'est jamais saisi deux fois.

## Conséquences

- Deux mises à jour réelles avec le même texte ne peuvent pas coexister :
  il faut un compte rendu différent (ce qui est le cas en pratique).
- Clôturer reste le rôle de `ops task close`.
