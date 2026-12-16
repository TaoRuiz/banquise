# 0012 : Passbolt via go-passbolt-cli

- **Statut** : Remplacée par [0013](0013-passbolt-native-encryption.md) (2026-12-15)

## Contexte

Le brief suggérait d'utiliser la CLI officielle `go-passbolt-cli` plutôt que
de réécrire l'authentification GPG et le chiffrement.

## Décision

Connecteur Passbolt en sous-processus `passbolt … --json`, secrets passés par
l'environnement (`SERVERADDRESS`, `USERPRIVATEKEY`, `USERPASSWORD`).

## Conséquences

- Le ping fonctionnait, mais `passbolt create resource` n'accepte le mot de
  passe à stocker qu'en argument (`--password`) : il serait visible dans la
  liste des processus du conteneur pendant l'appel, contraire au brief.
- Abandonnée au profit de 0013, à la demande de l'utilisateur.
