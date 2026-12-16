# 0025 : Pas de docstring sur les fonctions de test

- **Statut** : Acceptée (2026-12-15)

## Contexte

Le `CLAUDE.md` du projet demande une docstring par fonction, mais aussi de
ne pas paraphraser l'évident. Les fonctions de test portent déjà des noms
explicites (ex. `test_repeated_problem_creates_no_second_task`).

## Décision

Les fonctions de test (`test_…`) n'ont pas de docstring : leur nom suffit.
Les modules de test et les fixtures gardent la leur. Règle ajoutée au
`CLAUDE.md` du projet.

## Conséquences

- Un test dont le nom ne suffit pas à comprendre l'intention prend une
  docstring courte (ex. le test du tenant absent, qui explique le 400 de
  NetBox).
