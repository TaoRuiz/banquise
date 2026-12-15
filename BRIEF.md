# POC « ops » : brief pour Claude Code

> Ce fichier est le cahier des charges du POC. Lis-le en entier avant d'écrire du code.
> Construis **étape par étape** (section 8) et arrête-toi à la fin de chaque étape pour que je valide.
> **Minimalisme obligatoire** : pas de techno, de couche ou d'abstraction qui ne sert pas directement la démo.

---

## 1. Contexte et objectif

L'entreprise est un éditeur logiciel qui fait aussi de l'hébergement pour ses clients. Utilisateurs : devs, chefs de projet (CP), admins sys.

Aujourd'hui, chaque intervention oblige à ressaisir la même information dans plusieurs outils. Le POC doit **démontrer la viabilité de l'approche** en prouvant que :

1. des outils open source standards **communiquent entre eux** et font le travail ;
2. la **saisie et la création des tâches sont automatisées** : zéro ressaisie (c'est le cœur de la démo) ;
3. l'automatisation **se greffe aux gros playbooks Ansible existants** en ~3 lignes, sans les réécrire.

Le POC n'a pas à tout trancher : il montre des apps qui communiquent et font le job.

## 2. Stack de la démo

| Rôle | Outil | Utilisé dans |
|---|---|---|
| Projets, tâches, temps, Gantt, **wiki client** | OpenProject | WF 1, 2, 3, 4 |
| Inventaire du parc (VM, clients, apps) | NetBox | WF 1, 4 |
| Secrets | Passbolt | WF 1, 2, 4 |
| Supervision | Icinga 2 + Icinga Web 2 + module **Director** | WF 1, 3, 4 |
| Procédures génériques | BookStack (démarré avec le banc) | WF 2 |
| Automatisation | Ansible (lancé depuis le conteneur `ansible` du banc, qui joue le poste d'admin sys) | WF 1, 2, 4 |
| Colle | repo `ops` en Python (ce que tu vas écrire) | tous |

## 3. Règles non négociables

- **Actions infra simulées** : création/extinction de VM, snapshot, htaccess, vhost = `echo` + écriture d'un fichier de rapport (`reports/<date>_<action>.txt`). Aucune vraie VM.
- **Appels API réels** vers OpenProject, NetBox, Icinga Director, Passbolt (et BookStack si WF 2).
- **Secrets jamais en clair en paramètre** (ni CLI, ni variable Ansible en clair, ni log). Les jetons d'API viennent de variables d'environnement / `.env` non commité (`.env.example` fourni). Les MDP générés vont dans Passbolt ; NetBox et le wiki ne contiennent **qu'un lien** vers Passbolt.
- **Dry-run partout** : `--dry-run` affiche les appels qui seraient faits, sans rien écrire.
- **Idempotence raisonnable** : relancer une action ne crée pas de doublon (rechercher avant de créer).
- **On ne supprime rien** : on éteint, on passe `offline`, on archive.
- Le projet OpenProject **existe avant** le playbook ; son identifiant est le paramètre principal d'Ansible.
- Docker compose = **banc de démo uniquement**. L'entreprise n'utilise pas Docker en prod : le README doit le dire clairement.

## 4. Architecture du repo `ops`

```
ops/
├── README.md                  # lancement de la démo en < 10 commandes
├── .env.example
├── pyproject.toml             # deps : httpx, typer, pydantic-settings (+ fastapi/uvicorn pour WF 3)
├── ops/
│   ├── config.py              # lecture des URL / jetons depuis l'environnement
│   ├── connecteurs/           # 1 fichier par outil, appels HTTP bruts, rien de métier
│   │   ├── openproject.py
│   │   ├── netbox.py
│   │   ├── icinga.py          # API Director + API Icinga 2 si besoin
│   │   ├── passbolt.py
│   │   └── bookstack.py       # seulement si WF 2
│   ├── actions/
│   │   ├── lecture/           # ex. trouver_projet, trouver_vm, tache_ouverte_pour_alerte
│   │   └── ecriture/          # ex. creer_tache, creer_vm, creer_host, maj_fiche_client,
│   │                          #     stocker_secret, cloturer_tache, archiver_client
│   ├── cli.py                 # Typer : `ops <action> ...`
│   └── webhook.py             # FastAPI minimal, 1 route pour les alertes Icinga (WF 3)
├── ansible/
│   ├── roles/ops_sync/        # rôle de fin de playbook : appelle la CLI `ops`
│   ├── nouveau_client.yml     # WF 1 (infra simulée + include ops_sync)
│   ├── htaccess.yml           # WF 2 cas 3
│   └── inactivite_client.yml  # WF 4
├── demo/
│   ├── docker-compose.yml     # services de démo uniquement
│   └── seed.py                # données de départ (projet client, templates Icinga, dossier Passbolt...)
└── reports/                   # rapports des actions infra simulées (gitignored)
```

Principes :
- Les **actions** sont des fonctions Python bien nommées, réutilisées telles quelles par la CLI, Ansible et le webhook. Une future surcouche MCP les exposerait aussi, mais **pas dans ce POC** (le mentionner seulement dans le README).
- Le rôle Ansible `ops_sync` appelle la CLI `ops` installée sur la machine qui lance Ansible (`ansible.builtin.command`), avec les jetons passés par l'environnement, pas en argument.
- Intégration dans un playbook existant, objectif visible dans la démo :

```yaml
  - name: Synchroniser les outils
    ansible.builtin.include_role:
      name: ops_sync
```

## 5. Workflows à implémenter

### WF 1 : nouveau client (PRIORITAIRE, démo)
Préalable : le CP a créé le projet OpenProject avec ses membres (fait par `seed.py`).

L'admin sys lance `ansible-playbook nouveau_client.yml -e projet=<id> -e type_vm=web -e mode=dediee ...` :
1. Infra **simulée** : création de VM → rapport.
2. MDP générés par Ansible → `passbolt.stocker_secret()` dans un dossier du client ; on récupère le lien.
3. `ops_sync` en fin de playbook :
   - `openproject.creer_tache()` : tâche datée, **terminée**, avec récap et **temps passé** saisi ;
   - `netbox.creer_vm()` : VM rattachée au client (tenant) et à l'app, lien Passbolt en commentaire/champ perso ;
   - `icinga.creer_host()` : via l'API Director, template choisi selon le type (web/WP, BDD, mutualisé), puis déploiement de la config Director ;
   - `wiki.maj_fiche_client()` : fiche client (serveur, environnements, URL, lien Passbolt).

### WF 3 : alerte de supervision (PRIORITAIRE, démo)
1. Icinga détecte la panne (alerte après 2 à 3 contrôles en échec : `max_check_attempts`).
2. Une **commande de notification Icinga** (petit script shell + `curl`) appelle le webhook `ops` → crée une tâche OpenProject (client, host, sonde, lien Icinga) assignée à l'admin sys.
3. **Anti-doublon** : l'ID de la tâche est conservé (fichier d'état JSON clé `host!service`, ou custom var), donc une alerte persistante = une seule tâche.
4. Retour OK → commentaire ajouté à la tâche. L'admin sys clôture lui-même avec temps et cause.
5. Pour la démo : un moyen simple de **provoquer la panne** (ex. sonde HTTP sur une URL qu'on coupe, ou check passif forcé en CRITICAL via l'API Icinga).

Hors périmètre : notifications Mattermost / mail / astreinte.

### WF 2 : support client (si le temps le permet)
Seul le **cas 3** demande du code Ansible : `htaccess.yml -e projet=<id> -e tache=<id>` génère le MDP, l'écrit dans Passbolt, applique le htaccess (**simulé**), clôture la tâche OpenProject avec le temps. Le lien Passbolt est déjà dans la fiche client.
Cas 1 et 2 (dev + Claude Code qui renseigne la tâche, le temps et la doc, après validation du dev) : exposer simplement les actions en CLI (`ops tache maj`, `ops doc ecrire`) ; pas de MCP.

### WF 4 : mise en inactivité d'un client (si le temps le permet)
`inactivite_client.yml -e projet=<id>`, dans cet ordre :
1. snapshot + extinction VM dédiée, ou coupure du seul vhost en mutualisé (**simulés**) ;
2. NetBox : VM en `offline` ;
3. Icinga : host désactivé (sinon WF 3 crée une tâche de panne : à montrer !) ;
4. Passbolt : secrets déplacés dans un dossier « Archives » à accès restreint ;
5. fiche client : « Inactif depuis le … » ;
6. tâche clôturée avec le temps, puis projet OpenProject **archivé en dernier**.

## 6. Banc de démo (docker compose)

- Un seul `demo/docker-compose.yml` : OpenProject (image all-in-one), NetBox (s'inspirer de `netbox-community/netbox-docker`), Passbolt + MariaDB, Icinga 2 + Icinga Web 2 + Director + base, BookStack + MariaDB, et un conteneur `ansible` (Python + ansible-core, repo monté dans `/workspace`) qui lance les playbooks.
- Prévoir **8 à 16 Go de RAM**. Ajouter des healthchecks et un script d'attente.
- Icinga en Docker est moins standard : s'il bloque plus d'une heure, proposer l'alternative d'une petite VM Debian avec les paquets officiels, et me demander.
- `seed.py` crée les jetons d'API si possible, sinon le README explique où les créer à la main (une fois).
- **Vérifie les versions et images actuelles** sur les docs officielles avant d'écrire le compose : n'invente pas de tags.

## 7. Points techniques à vérifier en premier (risques)

1. **Wiki OpenProject via API** : l'API v3 ne permet peut-être pas d'écrire une page wiki. Vérifie. Plan B, dans l'ordre : description / champs personnalisés du projet OpenProject (écrivables via `PATCH /api/v3/projects/{id}`), sinon page BookStack. Dis-moi ce que tu choisis.
2. **Authentification Passbolt** : l'API exige une authentification GPG (GPGAuth ou JWT signé) et le chiffrement des secrets côté client. Utilise une librairie existante ou la CLI officielle `go-passbolt-cli` plutôt que de tout réécrire, et isole ça dans `connecteurs/passbolt.py`.
3. **Icinga Director** : création de host via son API REST, puis appel de déploiement (`config/deploy`). Les templates (web, bdd, mutualise) sont créés par `seed.py`.
4. **Webhook depuis le conteneur Icinga** : le script de notification doit joindre le service `ops` (sur l'hôte ou en conteneur). Choisis la solution la plus simple et documente-la.

Fais un petit test de chacun de ces points (étape 2) avant de construire les workflows.

## 8. Ordre de construction (arrête-toi après chaque étape)

1. **Banc de démo** : compose qui démarre, chaque UI accessible, jetons d'API obtenus, README de lancement.
2. **Connecteurs** : un appel minimal qui marche par outil (`ops ping <outil>`), et réponses aux 4 risques de la section 7.
3. **Actions + CLI** pour WF 1, avec `--dry-run`. Test manuel de chaque action.
4. **Rôle `ops_sync` + playbook `nouveau_client.yml`** (infra simulée). Démo WF 1 de bout en bout.
5. **WF 3** : webhook, commande de notification, anti-doublon, commentaire au retour OK, déclenchement de panne.
6. **Script de démo** `demo/SCENARIO.md` : la suite exacte de commandes et d'écrans à montrer (≈ 10 min).
7. *(Optionnel)* WF 4, puis WF 2 cas 3.

Tests : quelques tests unitaires des actions avec les connecteurs mockés suffisent. Pas de CI.

## 9. Critères de réussite de la démo

- [ ] Depuis un projet OpenProject vide, **un seul** `ansible-playbook` produit : une tâche terminée avec temps saisi, une VM dans NetBox rattachée au client, un host supervisé dans Icinga, une fiche client renseignée, un secret dans Passbolt. **Aucune saisie manuelle.**
- [ ] Le diff montré pour greffer `ops_sync` à un playbook existant fait ~3 lignes.
- [ ] Une panne provoquée crée **une seule** tâche OpenProject assignée à l'admin sys, même si l'alerte persiste ; le retour OK ajoute un commentaire.
- [ ] Aucun secret en clair dans les commandes, les logs, NetBox ou le wiki (seulement des liens Passbolt).
- [ ] `--dry-run` montre ce qui serait fait sans rien écrire.
- [ ] Relancer le playbook WF 1 ne crée pas de doublon.
- [ ] Le banc démarre en suivant le README, sur une machine de 16 Go.
- [ ] *(Bonus)* WF 4 : client inactif, host Icinga désactivé, donc **pas** de tâche de panne.

## 10. Hors périmètre / questions en suspens

Ne pas implémenter, mais lister dans le README :
- Notifications d'alerte (Mattermost, mail, astreinte) : organisation à définir. Piste : Mattermost en temps réel, mail pour les CRITICAL durables et l'astreinte.
- Mutualisé inactif : durée de conservation de la BDD du client.
- Domaines et certificats d'un client inactif : arrêt du renouvellement ou restitution.
- Import automatique NetBox → Icinga Director (NetBox seule source de vérité) : piste v2.
- Surcouche MCP / portail, synchro LDAP/AD (groupes OpenProject = édition Enterprise), Semaphore UI : plus tard.
- Autres cas : arrivée/départ collaborateur, mise en prod, renouvellements (certifs, domaines, MAJ sécu), changement d'infra, reporting temps/facturation.

## 11. État d'avancement (à mettre à jour avant chaque commit)

Sert à interrompre puis reprendre le travail. Branche en cours : `feat/project_init`.

**Fait**
- `CLAUDE.md` : langue (code en anglais, commentaires et docs en français), commentaires détaillés.
- `.gitignore` (`.env`, `reports/`, Python, `.idea/`).
- Étape 1, partie 1 : `demo/docker-compose.yml` avec OpenProject 18, NetBox v4.7 (+ worker, PostgreSQL, 2 Valkey), Passbolt CE 5.19 (+ MariaDB), BookStack v26.12 (+ MariaDB) et le conteneur `ansible` (`demo/ansible-runner/Dockerfile`). Secrets internes dans `demo/.env` (modèle : `demo/.env.example`). Tous les services passent `healthy`, les 4 UI répondent en HTTP 200. Lancement décrit dans le README.
- Étape 1, partie 2 : Icinga dans le compose, en images officielles : `icinga2` 2.16 (maître, API 5665), `icingadb` 1.6 + `icingadb-redis` (Valkey), `icinga-db` (MariaDB avec les bases icingadb, icingaweb, director), `icingaweb2` 2.14 (modules Icinga DB Web + Director, configurés par variables d'environnement) sur le port 8083, et `director-init` (une seule exécution : migrations, kickstart, premier déploiement). Scripts du banc dans `demo/icinga/`. Vérifié : connexion Icinga Web OK, API REST Director OK (zones importées), déploiement Director OK.
- Étape 1, partie 3 : jetons d'API OpenProject, NetBox et BookStack dans `.env`, chacun vérifié par un appel à son API.
- Étape 1, partie 4 : compte admin Passbolt `admin@example.com` créé en CLI et activé dans le navigateur (commande dans le README). Phrase de passe connue de l'utilisateur seulement, jamais stockée dans le repo. **Étape 1 terminée.**
- Étape 2, partie 1 (mise en place Python) : `pyproject.toml` (hatchling ; httpx, typer, pydantic-settings), `ops/config.py` (pydantic-settings, `.env` à la racine, secrets en `SecretStr`), `ops/cli.py` (Typer). Le conteneur `ansible` installe ops en mode éditable au démarrage (`ops --help` sert de healthcheck). `.env.example` à la racine contient les URL vues depuis le réseau du banc ; `demo/create-api-tokens.sh` crée `.env` depuis ce modèle et remplace les `changeme` (y compris le mot de passe Director).
- Étape 2, partie 2 : connecteurs `ops/connectors/` openproject, netbox, bookstack, icinga (Director), chacun avec `build_client()` et `ping()` ; commande `ops ping <outil>`. Vérifié depuis le conteneur `ansible` : les 4 pings OK, un jeton invalide donne un échec lisible (code 1) sans afficher de secret.

**Décisions prises**
- Ansible tourne dans le conteneur `ansible` du banc et non sur l'hôte.
- BookStack démarre avec le banc (plus de profil optionnel).
- Passbolt servi en HTTP (`PASSBOLT_SSL_FORCE=false`) pour éviter un certificat auto-signé sur la machine de démo.
- Icinga en Docker avec Icinga DB (l'ancien backend IDO est obsolète). Un seul utilisateur d'API Icinga 2 (`icingaweb`) pour Icinga Web 2 et Director. Pas de démon Director (inutile pour créer des hosts et déployer via l'API).
- Mots de passe du banc générés aléatoirement dans `demo/.env` (on garde ceux-là pour l'instant).
- Pas de script d'attente : `docker compose up -d --wait` attend que tous les services soient `healthy`.
- Icinga DB conservé (≈ 50 Mo) pour voir l'état des hosts et la panne dans Icinga Web pendant la démo.
- Jetons d'API créés par `demo/create-api-tokens.sh` (console Rails pour OpenProject, API « provision » pour NetBox, console Laravel pour BookStack) et rangés dans `.env` à la racine (modèle : `.env.example`). Script idempotent, valeurs jamais affichées. Icinga Director : identifiants `icingaadmin` pour l'instant.
- Une même branche `feat/project_init` pour le banc (« init ») et la mise en place des outils (« initial setup »), puis l'étape 2.
- ops tourne dans le conteneur `ansible` et appelle les outils par leur nom de service (URL dans `.env`). OpenProject accepte ce nom grâce à `OPENPROJECT_ADDITIONAL__HOST__NAMES`, sinon l'API répond 400.

**Réponses aux risques de la section 7 (tests faits à la main, objets de test supprimés ensuite)**
- Risque n° 1, fiche client : l'API v3 d'OpenProject ne permet **pas** d'écrire une page wiki (`/api/v3/wiki_pages/{id}` : `GET` seulement, plus l'ajout de pièces jointes). Plan B validé : `PATCH /api/v3/projects/{id}` avec `{"description": {"raw": "<markdown>"}}` → 200, Markdown (tableaux, liens) rendu en HTML sur la page d'accueil du projet. **Choix : la fiche client est la description du projet OpenProject.** BookStack reste disponible si on veut une page séparée.
- Risque n° 3, Director : `POST /director/host` (template avec `check_command` et `max_check_attempts`, puis host qui l'importe, avec `vars`) → 201, puis `POST /director/config/deploy` → 200. Le host apparaît dans l'API Icinga 2 avec ses attributs. Suppression : `DELETE /director/host?name=…`.
- Risque n° 4, webhook : tous les conteneurs partagent le réseau compose ; `icinga2` (qui a `curl`) joint un service HTTP du conteneur `ansible` par son nom (`http://ansible:<port>`, testé → 200). **Choix : à l'étape 5, le webhook tournera dans un service compose dédié `ops-webhook` (même image que `ansible`), appelé par `curl http://ops-webhook:<port>/…` depuis la commande de notification.**

- Risque n° 2, Passbolt : compte dédié `ops@example.com` (rôle user) créé **sans navigateur** par `demo/create-passbolt-account.sh` : inscription en CLI serveur, clé GPG RSA 3072 générée dans le conteneur (clé principale pour signer, sous-clé pour chiffrer), activation par `POST /setup/complete/{id}.json`. Clé privée dans `.passbolt/ops-private.asc` (gitignored, 600), identifiant et phrase de passe dans `.env`.
  - Premier essai avec go-passbolt-cli abandonné : il n'accepte le mot de passe à stocker qu'en argument (`--password`), donc visible dans la liste des processus. **Décision de l'utilisateur : on chiffre nous-mêmes.**
  - Connecteur `ops/connectors/passbolt.py` natif (httpx + python-gnupg, gpg du conteneur) : connexion JWT par challenge GPG (`/auth/verify.json`, `/auth/jwt/login.json`, version de protocole `1.0.0`, domaine = `PASSBOLT_PUBLIC_URL` exact, sinon refus), trousseau GPG temporaire par session. Signature forcée par la clé principale (`<empreinte>!`), seule acceptée par le serveur.
  - L'instance n'autorise que les ressources **v5** : métadonnées (`PASSBOLT_RESOURCE_METADATA`) chiffrées pour la clé de métadonnées partagée (`/metadata/keys.json`, `metadata_key_type: shared_key`), secret (`PASSBOLT_SECRET_DATA`) chiffré pour la clé d'ops. `create_resource()` testé : création, relecture du secret chiffré, déchiffrement identique, puis suppression de la ressource de test.
  - `ops ping passbolt` OK ; une mauvaise phrase de passe donne un message clair.

**Étape 2 terminée** : les 5 `ops ping` passent depuis le conteneur `ansible`.

**À prévoir à l'étape 3** : partager les secrets du client (dossier Passbolt) avec les humains (admin ou groupe), ce qui demande de chiffrer le secret pour leurs clés aussi.

**Prochaine étape : étape 3 (actions + CLI pour WF 1, avec `--dry-run`).**
