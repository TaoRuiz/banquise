# 0015 : Un dossier Passbolt par client, partagé avec l'admin sys

- **Statut** : Acceptée (2026-12-15)

## Contexte

ops écrit les mots de passe générés par Ansible avec son propre compte (voir
0011). Sans partage, lui seul pourrait les lire. Le brief demande que NetBox
et la fiche client contiennent un lien vers Passbolt.

## Décision

- Un dossier par client, nommé comme le projet OpenProject, créé au premier
  secret.
- Dossier et secrets partagés (propriétaire) avec le compte humain
  `PASSBOLT_SHARE_WITH_USERNAME` ; le secret est rechiffré pour sa clé au
  moment de la création, tant que le mot de passe est connu.
- Le lien écrit dans les autres outils pointe vers le dossier du client.
- Le mot de passe est lu sur l'entrée standard de `ops secret store`, jamais
  en argument.

## Conséquences

- Un seul destinataire humain pour le POC ; en production, partager plutôt
  avec un groupe Passbolt (créé par un admin, ops n'ayant qu'un rôle user).
- Un secret déjà présent (même nom dans le dossier) n'est ni recréé ni
  modifié.
