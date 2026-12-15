# 0024 : Contrat du playbook htaccess (WF 2, cas 3)

- **Statut** : Acceptée (2026-12-15)

## Contexte

Le brief prévoit `htaccess.yml -e projet=<id> -e tache=<id>`. Mais un
client peut avoir plusieurs sites, et le site à protéger ne se déduit ni
du projet ni de la tâche, sauf à lire du texte libre.

## Décision

- Paramètre en plus : `-e site=<URL>` (obligatoire). Facultatifs :
  `-e htaccess_user=` (défaut `client`), `assignee`, `spent_hours`.
- Le secret Passbolt s'appelle « htaccess <site> », dans le dossier du
  client.
- Le htaccess (simulé) n'est appliqué que si le secret vient d'être
  rangé. À la relance, le secret existe déjà : réappliquer un nouveau mot
  de passe le rendrait différent de celui de Passbolt.
- La tâche est clôturée par `ops task close`, dans cet ordre : commentaire
  (avec le lien du dossier Passbolt), temps passé, puis statut fermé. Une
  tâche déjà fermée n'est pas touchée, et le temps n'est jamais saisi deux
  fois. Une tâche d'un autre client est refusée.

## Conséquences

- Changer le mot de passe d'un site déjà protégé demandera une autre
  commande (rotation), hors POC.
