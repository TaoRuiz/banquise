# 0029 : Contrat de `ops doc write` (WF 2, cas 1 et 2)

- **Statut** : Acceptée (2026-12-16)

## Contexte

Le brief demande d'exposer en CLI l'écriture de la doc technique, pour
qu'un dev assisté de Claude Code la range dans BookStack après validation.
Le connecteur BookStack ne servait qu'au `ping`.

## Décision

`ops doc write <projet> <titre> [--dry-run]`, contenu Markdown lu sur
l'entrée standard (une page est longue et pleine de guillemets) :

- un livre BookStack par client, au nom du projet OpenProject, créé s'il
  manque ; les pages vont directement dedans ;
- page retrouvée par son titre exact : créée si absente, mise à jour si le
  contenu diffère (BookStack garde la révision précédente), laissée telle
  quelle si identique ;
- le compte rendu donne le lien `/link/<id>` de la page, construit avec la
  nouvelle clé `BOOKSTACK_PUBLIC_URL` (l'API ne renvoie pas l'URL des pages).

## Conséquences

- BookStack contient aussi la doc propre à chaque client, plus seulement
  des procédures génériques.
- Renommer le projet OpenProject crée un nouveau livre : l'ancien reste.
