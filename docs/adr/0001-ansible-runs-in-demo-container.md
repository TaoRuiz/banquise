# 0001 : Ansible et la CLI ops tournent dans un conteneur du banc

- **Statut** : Acceptée (2026-12-14)

## Contexte

Le brief prévoyait de lancer Ansible depuis l'hôte. Sur le banc, il faut une
machine qui joue le poste d'admin sys et qui joigne tous les outils.

## Décision

Un service compose `ansible` (Python 3.14 + ansible-core, image construite par
`demo/ansible-runner/Dockerfile`) monte le repo dans `/workspace`. La CLI ops y
est installée en mode éditable au démarrage du conteneur.

## Conséquences

- L'hôte n'a besoin que de Docker ; pas d'installation Python ni Ansible.
- Une modification du code est prise en compte sans réinstaller.
- Les fichiers écrits par le conteneur (root) dans le repo doivent être
  évités ou rendus à l'utilisateur de l'hôte (`PYTHONDONTWRITEBYTECODE`, `chown`).
