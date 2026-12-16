"""Actions métier d'ops, réutilisées telles quelles par la CLI, Ansible et le webhook.

  - read  : recherches sans effet de bord (trouver un projet…) ;
  - write : créations et mises à jour. Chacune cherche avant de créer
    (relancer ne crée pas de doublon) et accepte `dry_run` : elle annonce
    alors ce qu'elle ferait, sans rien écrire.
"""
