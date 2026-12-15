# 0022 : Mode d'hébergement déduit du template Director

- **Statut** : Acceptée (2026-12-15)

## Contexte

À la mise en inactivité, une VM dédiée est éteinte (après snapshot), mais
en mutualisé on coupe seulement le vhost du client. NetBox ne stocke pas le
mode d'hébergement.

## Décision

`ops vm list <projet>` renvoie en JSON, pour chaque VM du client : nom,
statut NetBox, application et mode d'hébergement. Ce mode est déduit du
template du host dans Director : `mutualise` donne `shared`, tout autre
template (ou une VM non supervisée) donne `dedicated`.

Le playbook ne simule l'arrêt que pour les VM pas encore `offline` : le
relancer ne refait pas les actions d'infra.

## Conséquences

- Pas de champ de plus dans NetBox pour le POC.
- Piste v2 : un champ NetBox « mode d'hébergement », si NetBox devient la
  seule source de vérité (voir les questions en suspens du brief).
