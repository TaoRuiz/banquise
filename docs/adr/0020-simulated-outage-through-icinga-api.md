# 0020 : Panne de démo provoquée par l'API Icinga

- **Statut** : Acceptée (2026-12-15)

## Contexte

Les contrôles des VM simulées répondent toujours OK (ADR 0014). La démo
doit provoquer une panne à volonté, puis le retour à la normale.

## Décision

`demo/simulate-outage.sh <host> [--recover]`, via l'API Icinga 2 (appelée
depuis le conteneur `icinga2`, identifiants passés à `curl` par l'entrée
standard) :

- panne : contrôles actifs du host coupés, puis 3 résultats DOWN envoyés
  (3 = `max_check_attempts`) : état dur, notification ;
- fin : un résultat UP, puis contrôles actifs rétablis.

Sans couper les contrôles actifs, le prochain contrôle `dummy` (OK)
annulerait la panne avant la fin de la démo.

## Conséquences

- Le script est propre au banc : il ne fait pas partie d'ops.
