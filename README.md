# Banquise : POC « ops »

Le cahier des charges est dans `BRIEF.md`.

## Banc de démo

> Le banc tourne sous Docker compose **uniquement pour la démonstration**.
> En production, ces outils sont installés sur leurs propres serveurs, sans Docker.

Prérequis : Docker avec le plugin compose, 16 Go de RAM.

```bash
cd demo
cp .env.example .env          # puis remplacer chaque « changeme » (voir les commentaires du fichier)
# --wait rend la main quand tous les services sont « healthy » (plusieurs minutes au premier démarrage)
docker compose up -d --build --wait
```

| Outil | URL | Compte |
|---|---|---|
| OpenProject | http://localhost:8080 | `admin` / `OPENPROJECT_ADMIN_PASSWORD` |
| NetBox | http://localhost:8000 | `admin` / `NETBOX_ADMIN_PASSWORD` |
| Passbolt | http://localhost:8082 | compte admin à créer (étape à venir) |
| BookStack | http://localhost:6875 | `admin@admin.com` / `password` |
| Icinga Web 2 (+ Director) | http://localhost:8083 | `icingaadmin` / `ICINGAWEB_ADMIN_PASSWORD` |

Les mots de passe se lisent dans `demo/.env` (par exemple : `grep ADMIN_PASSWORD demo/.env`).

### Jetons d'API

Une fois le banc démarré, depuis la racine du repo :

```bash
demo/create-api-tokens.sh   # crée les jetons OpenProject, NetBox et BookStack dans .env
```

Le script ne recrée pas un jeton déjà présent dans `.env` et n'affiche jamais les valeurs.

La machine qui lance Ansible est le conteneur `ansible` :

```bash
docker compose exec ansible bash   # le repo est monté dans /workspace
```
