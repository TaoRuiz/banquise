# 0023 : Secrets d'un client inactif rangés dans « Archives »

- **Statut** : Acceptée (2026-12-15)

## Contexte

Le brief demande de déplacer les secrets d'un client inactif dans un
dossier « Archives » à accès restreint, sans rien supprimer.

## Décision

- `ops secret archive <projet>` déplace le dossier du client
  (`PUT /move/folder/{id}.json`) dans « Archives ».
- « Archives » est créé au premier besoin et partagé avec le seul compte
  `PASSBOLT_SHARE_WITH_USERNAME` (l'admin sys), en plus d'ops.
- Vérifié en base : le dossier du client est rangé dans « Archives » dans
  l'arborescence d'ops comme dans celle de l'admin.

## Conséquences

- Dans le POC, seul l'admin a accès aux dossiers clients : l'accès est
  donc déjà restreint. Avec des équipes partagées, il faudrait aussi
  retirer leurs droits sur le dossier archivé (non fait).
