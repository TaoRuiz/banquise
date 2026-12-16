# 0018 : Webhook protégé par jeton, notification envoyée en formulaire

- **Statut** : Acceptée (2026-12-15)

## Contexte

Le webhook crée des tâches dans OpenProject : n'importe quel conteneur du
réseau ne doit pas pouvoir le faire. Le conteneur Icinga n'a que `curl`
(ni `jq` ni Python) pour construire la requête.

## Décision

- Jeton partagé `OPS_WEBHOOK_TOKEN` (généré dans `demo/.env`, donné par le
  compose aux seuls services `icinga2` et `ops-webhook`), envoyé en
  `Authorization: Bearer`. Le script le passe à `curl` par l'entrée
  standard (`-H @-`), jamais en argument. Comparaison à temps constant ;
  un webhook sans jeton configuré refuse tout (401).
- Corps en `application/x-www-form-urlencoded` (`curl --data-urlencode`) :
  encodage correct des messages sans outil JSON. Décodé avec `parse_qs`,
  sans la dépendance `python-multipart`.

## Conséquences

- Le jeton n'est pas dans le `.env` de la CLI : elle n'en a pas besoin.
