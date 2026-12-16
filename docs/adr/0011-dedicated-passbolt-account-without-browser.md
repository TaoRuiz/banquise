# 0011 : Compte Passbolt dédié à ops, créé sans navigateur

- **Statut** : Acceptée (2026-12-15)

## Contexte

L'API Passbolt exige un compte avec une clé GPG. Le compte admin humain est
activé dans le navigateur, et sa clé reste dans l'extension.

## Décision

ops a son propre compte `ops@example.com` (rôle user), créé par
`demo/create-passbolt-account.sh` : inscription en CLI serveur, clé RSA 3072
générée dans le conteneur (clé principale pour signer, sous-clé pour
chiffrer), activation par `POST /setup/complete/{id}.json`. Clé privée dans
`.passbolt/ops-private.asc` (gitignored, 600) ; identifiant et phrase de passe
dans `.env`.

## Conséquences

- Les actions d'ops sont tracées sous un compte identifiable.
- Pour que les humains voient les secrets d'un client, ops devra les partager
  (dossier client), donc les chiffrer aussi pour leurs clés (étape 3).
