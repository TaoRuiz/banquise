# Banquise : POC « ops »

Le cahier des charges est dans `BRIEF.md`. Le déroulé de la démo (≈ 10 min) est dans [`demo/SCENARIO.md`](demo/SCENARIO.md).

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
| Passbolt | http://localhost:8082 | `admin@example.com`, avec l'extension Passbolt du navigateur (voir ci-dessous) |
| BookStack | http://localhost:6875 | `admin@admin.com` / `password` |
| Icinga Web 2 (+ Director) | http://localhost:8083 | `icingaadmin` / `ICINGAWEB_ADMIN_PASSWORD` |

Les mots de passe se lisent dans `demo/.env` (par exemple : `grep ADMIN_PASSWORD demo/.env`).

### Compte admin Passbolt

Passbolt chiffre les secrets côté navigateur : le compte doit être activé avec l'extension Passbolt.

```bash
cd demo
docker compose exec passbolt su -m -c "/usr/share/php/passbolt/bin/cake passbolt register_user -u admin@example.com -f Admin -l Demo -r admin" -s /bin/sh www-data
```

Ouvrir le lien affiché dans le navigateur équipé de l'extension, puis choisir une phrase de passe et conserver le kit de récupération.

### Jetons d'API

Une fois le banc démarré, depuis la racine du repo :

```bash
demo/create-api-tokens.sh          # crée .env depuis .env.example et y range les accès API
demo/create-passbolt-account.sh    # crée et active le compte Passbolt d'ops (clé GPG dans .passbolt/)
```

Les deux scripts ne recréent pas un accès déjà renseigné et n'affichent jamais les secrets.

### Données de démo

Crée le projet client « Boulangerie Martin » (avec un chef de projet et un admin sys), le site et le cluster NetBox, et les templates de host Icinga. Rejouable sans doublon :

```bash
cd demo
docker compose exec ansible python demo/seed.py
```

Vérifier tous les accès :

```bash
cd demo
for tool in openproject netbox bookstack icinga passbolt; do docker compose exec ansible ops ping $tool; done
```

### CLI ops

La CLI est installée dans le conteneur `ansible` à son démarrage, depuis le repo monté :

```bash
cd demo
docker compose exec ansible ops --help
```

La machine qui lance Ansible est le conteneur `ansible` :

```bash
docker compose exec ansible bash   # le repo est monté dans /workspace
```

Actions du WF 1 (nouveau client), depuis ce conteneur. Toutes acceptent `--dry-run` et ne créent pas de doublon si on les relance :

```bash
# Le mot de passe se lit sur l'entrée standard, jamais en argument
generate-password | ops secret store boulangerie-martin "SSH root vm-web-01" --username root --uri ssh://vm-web-01
ops vm create boulangerie-martin vm-web-01 --application https://boulangerie-martin.fr
ops host create boulangerie-martin vm-web-01 --address 10.0.10.11 --vm-type web --hosting-mode dedicated
ops client-sheet update boulangerie-martin
ops task create boulangerie-martin "Mise en service de vm-web-01" --summary "…" --spent-hours 0.5 --assignee admin.sys
```

### WF 1 : nouveau client, en un seul playbook

Depuis un projet OpenProject vide (ex. `fromagerie-dupont`, créé par le seed) :

```bash
cd demo
docker compose exec -w /workspace/ansible ansible ansible-playbook new_client.yml \
  -e project=fromagerie-dupont -e vm_name=vm-web-fd01 -e vm_type=web \
  -e hosting_mode=dedicated -e application=https://fromagerie-dupont.fr
```

Résultat : un secret dans Passbolt (dossier du client, partagé avec l'admin), la VM dans NetBox, le host supervisé dans Icinga, la fiche client à jour, une tâche clôturée avec le temps passé, et le rapport de l'infra simulée dans `reports/`. Ajouter `--check` pour voir ce qui serait fait sans rien écrire. Rejouer la commande ne crée aucun doublon.

Greffer la synchronisation à un playbook existant (qui définit déjà `project`, `vm_name`…) :

```yaml
    - name: Synchroniser les outils
      ansible.builtin.include_role:
        name: ops_sync
```

### WF 3 : panne détectée par Icinga → tâche OpenProject

Le service `ops-webhook` reçoit les notifications d'Icinga pour tous les hosts créés par `ops host create`. Pour la démo, provoquer une panne puis le retour à la normale :

```bash
cd demo
./simulate-outage.sh vm-web-fd01             # host DOWN → tâche de panne assignée à admin.sys
docker compose logs -f ops-webhook           # rappel chaque minute → « déjà suivie : rien à faire »
./simulate-outage.sh vm-web-fd01 --recover   # host UP → commentaire sur la tâche
```

La tâche reste ouverte : l'admin sys la clôture lui-même avec le temps passé et la cause.

### WF 4 : mise en inactivité d'un client

```bash
cd demo
docker compose exec -w /workspace/ansible ansible ansible-playbook deactivate_client.yml -e project=fromagerie-dupont
```

Dans l'ordre :
1. arrêt de l'hébergement simulé, avec un rapport dans `reports/` ;
2. VM en offline dans NetBox ;
3. supervision désactivée dans Icinga, pour que le WF 3 n'ouvre pas de tâche de panne ;
4. dossier Passbolt rangé dans « Archives » ;
5. fiche client « Client inactif depuis le … » ;
6. tâche clôturée avec le temps, puis projet OpenProject archivé en dernier.

Rien n'est supprimé. `--check` montre tout sans écrire, et relancer ne fait rien de plus.

### WF 2, cas 3 : protection htaccess demandée par un client

La demande est une tâche ouverte dans le projet du client (ici la n° 44) :

```bash
cd demo
docker compose exec -w /workspace/ansible ansible ansible-playbook htaccess.yml \
  -e project=fromagerie-dupont -e task=44 -e site=https://preprod.fromagerie-dupont.fr
```

Le playbook génère le mot de passe, le range dans Passbolt, applique le htaccess (simulé, avec un rapport dans `reports/`), puis clôture la tâche : un commentaire avec le lien Passbolt, et 0,25 h de temps passé. Une tâche déjà clôturée n'est pas modifiée. Une tâche existante peut aussi se clôturer seule avec `ops task close`.

Tests unitaires (connecteurs mockés) :

```bash
docker compose exec ansible python -m pytest -p no:cacheprovider tests/
```
