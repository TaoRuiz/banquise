# 0013 : Passbolt : connexion et chiffrement faits par ops

- **Statut** : Acceptée (2026-12-15), remplace [0012](0012-passbolt-via-go-passbolt-cli.md)

## Contexte

Aucun secret ne doit passer en argument d'une commande (voir 0012).
L'instance Passbolt 5 n'autorise que les ressources au format v5.

## Décision

`ops/connectors/passbolt.py` parle directement à l'API, avec httpx et
python-gnupg (binaire gpg du conteneur), dans un trousseau GPG temporaire par
session :

- connexion JWT par challenge GPG (`/auth/verify.json`,
  `/auth/jwt/login.json`, protocole `1.0.0`, domaine = `PASSBOLT_PUBLIC_URL`
  exact) ; signature forcée par la clé principale (`<empreinte>!`), seule
  acceptée par le serveur ;
- ressources v5 : métadonnées chiffrées pour la clé de métadonnées partagée
  de l'instance (`shared_key`), secret chiffré pour la clé d'ops.

## Conséquences

- Plus de code à maintenir (≈ 200 lignes), mais aucun secret en argument.
- `go-passbolt-cli` est retiré de l'image `ansible`.
- Testé : création d'une ressource, relecture et déchiffrement identiques.
