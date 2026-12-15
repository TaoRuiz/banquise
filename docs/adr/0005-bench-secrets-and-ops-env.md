# 0005 : Secrets du banc et accès API d'ops dans deux `.env` générés

- **Statut** : Acceptée (2026-12-14)

## Contexte

Le brief interdit tout secret en clair dans le repo, les commandes ou les
logs. Le banc a ses propres secrets internes (bases, clés d'application), et
ops a besoin de jetons d'API.

## Décision

- `demo/.env` : secrets internes du banc, générés aléatoirement (modèle
  `demo/.env.example`). On garde des mots de passe aléatoires pour l'instant.
- `.env` à la racine : configuration d'ops (URL et accès API), modèle
  `.env.example`. Rempli par `demo/create-api-tokens.sh` (console Rails pour
  OpenProject, API « provision » pour NetBox, console Laravel pour BookStack)
  et `demo/create-passbolt-account.sh`.
- Scripts idempotents (une valeur autre que `changeme` n'est pas recréée), qui
  n'affichent jamais les secrets. Côté Python, secrets en `SecretStr`.

## Conséquences

- Les deux fichiers sont gitignorés ; `.env` est en droits 600.
- Les mots de passe admin se lisent dans `demo/.env`.
