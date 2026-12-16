# 0009 : Director appelé avec le compte `icingaadmin`

- **Statut** : Acceptée, provisoire (2026-12-14)

## Contexte

L'API REST de Director n'a pas de jetons : elle s'authentifie avec un compte
d'Icinga Web 2.

## Décision

ops utilise le compte administrateur `icingaadmin` ; son mot de passe est
recopié dans `.env` (`ICINGA_DIRECTOR_PASSWORD`) par
`demo/create-api-tokens.sh`.

## Conséquences

- Simple pour le POC ; un compte dédié à ops, aux droits limités à Director,
  serait préférable plus tard.
