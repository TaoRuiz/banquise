# 0016 : Contrat du rôle Ansible `ops_sync`

- **Statut** : Acceptée (2026-12-15)

## Contexte

Le rôle doit se greffer aux playbooks existants en ~3 lignes
(`include_role: ops_sync`), sans les réécrire, et respecter le dry-run et
l'interdiction des secrets en argument.

## Décision

- Variables par défaut du rôle reprises des noms usuels des playbooks
  (`project`, `vm_name`, `vm_address`, `vm_type`, `hosting_mode`,
  `application`, `assignee`, `spent_hours`) : un playbook qui les définit
  n'a rien d'autre à déclarer. Chaque valeur reste surchargeable
  (`ops_sync_*`).
- Les secrets à ranger sont une liste `ops_sync_secrets`
  ({name, username, uri, password}) déclarée par le playbook ; le mot de passe
  passe par l'entrée standard d'`ops secret store`, tâches en `no_log`.
- `ansible-playbook --check` ⇒ chaque appel d'ops tourne quand même
  (`check_mode: false`) mais avec `--dry-run`.
- Le rôle appelle la CLI en `argv` (pas de shell), et n'affiche que la sortie
  standard d'ops, qui ne contient jamais de secret.
- Temps passé : 0,5 h par défaut (`-e spent_hours=…`), car la durée
  d'exécution du playbook n'est pas le temps humain de l'intervention.

## Conséquences

- Rejouer un playbook est sans risque (actions idempotentes) ; seul le
  rapport simulé est réécrit.
- Les rapports d'infra simulée sont rendus au propriétaire du repo (le
  conteneur tourne en root).
