# 0003 : Passbolt servi en HTTP sur le banc

- **Statut** : Acceptée (2026-12-14)

## Contexte

Le compose officiel de Passbolt sert en HTTPS avec un certificat auto-signé,
source d'avertissements et de blocages de l'extension navigateur.

## Décision

Sur le banc, Passbolt est servi en HTTP (`PASSBOLT_SSL_FORCE=false`,
`APP_FULL_BASE_URL=http://localhost:8082`).

## Conséquences

- Acceptable uniquement parce que tout reste sur la machine de démo ; en
  production, HTTPS obligatoire.
- L'extension peut afficher un avertissement au premier accès.
