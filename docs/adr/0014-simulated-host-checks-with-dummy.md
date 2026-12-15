# 0014 : Contrôles de host simulés avec la commande Icinga `dummy`

- **Statut** : Acceptée (2026-12-15)

## Contexte

Les VM du POC sont simulées : leur adresse ne répond pas. Un vrai contrôle
(ping `hostalive`) passerait chaque host en panne et déclencherait le WF 3
(tâche d'alerte) pour tous les clients.

## Décision

Les templates de host `web`, `bdd` et `mutualise` (créés par `demo/seed.py`)
utilisent la commande `dummy` d'Icinga, qui renvoie l'état de la variable
`dummy_state` (0 = OK). `max_check_attempts` = 3 : alerte après 3 contrôles
en échec. La panne de démo (WF 3) sera provoquée explicitement à l'étape 5.

## Conséquences

- Les hosts créés par le WF 1 restent verts sans infra réelle.
- En production, les templates utiliseraient de vraies commandes de contrôle.
