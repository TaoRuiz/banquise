# 0027 : Nom de VM unique, tous clients confondus

- **Statut** : Acceptée (2026-12-16)

## Contexte

`ops vm create` cherchait la VM dans NetBox par son seul nom. Si une VM du
même nom existait chez un autre client, la commande répondait « déjà
présente : rien à faire ». La nouvelle VM n'était alors jamais inscrite, et
le playbook continuait sans le signaler.

## Décision

Un nom de VM est unique dans NetBox, tous clients confondus : il sert aussi
de nom de host Icinga. Une VM homonyme rattachée au même client (tenant de
même slug) reste un « rien à faire » ; rattachée à un autre client, ou à
aucun, c'est une erreur qui nomme le client propriétaire.

## Conséquences

- Une erreur de saisie du nom de VM arrête le playbook au lieu de passer
  inaperçue.
- L'idempotence du WF 1 est conservée pour le client concerné.
