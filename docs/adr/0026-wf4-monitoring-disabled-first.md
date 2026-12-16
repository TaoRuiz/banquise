# 0026 : WF 4, supervision désactivée avant l'arrêt de l'hébergement

- **Statut** : Acceptée (2026-12-16)

## Contexte

Le brief (section 5, WF 4) éteint la VM à l'étape 1 et ne désactive le host
Icinga qu'à l'étape 3. Entre les deux, Icinga verrait la VM tomber : l'alerte
passerait par le webhook du WF 3 et ouvrirait une tâche de panne pour un
client qu'on met justement en inactivité. Sur le banc, l'extinction est
simulée et rien ne se voit, mais le playbook sert de modèle pour la
production.

## Décision

`deactivate_client.yml` désactive d'abord la supervision (`ops host
disable`), puis arrête l'hébergement (simulé). Le reste suit l'ordre du
brief : NetBox, Passbolt, fiche client, tâche clôturée, projet archivé en
dernier.

## Conséquences

- Écart assumé avec l'ordre du brief.
- Aucune fenêtre pendant laquelle un client en cours d'inactivation peut
  déclencher une tâche de panne.
