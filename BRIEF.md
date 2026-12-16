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

- [x] Depuis un projet OpenProject vide, **un seul** `ansible-playbook` produit : une tâche terminée avec temps saisi, une VM dans NetBox rattachée au client, un host supervisé dans Icinga, une fiche client renseignée, un secret dans Passbolt. **Aucune saisie manuelle.**
- [x] Le diff montré pour greffer `ops_sync` à un playbook existant fait ~3 lignes.
- [x] Une panne provoquée crée **une seule** tâche OpenProject assignée à l'admin sys, même si l'alerte persiste ; le retour OK ajoute un commentaire.
- [x] Aucun secret en clair dans les commandes, les logs, NetBox ou le wiki (seulement des liens Passbolt).
- [x] `--dry-run` montre ce qui serait fait sans rien écrire.
- [x] Relancer le playbook WF 1 ne crée pas de doublon.
- [x] Le banc démarre en suivant le README, sur une machine de 16 Go.
- [x] *(Bonus)* WF 4 : client inactif, host Icinga désactivé, donc **pas** de tâche de panne.

## 10. Hors périmètre / questions en suspens

Ne pas implémenter, mais lister dans le README :
- Notifications d'alerte (Mattermost, mail, astreinte) : organisation à définir. Piste : Mattermost en temps réel, mail pour les CRITICAL durables et l'astreinte.
- Mutualisé inactif : durée de conservation de la BDD du client.
- Domaines et certificats d'un client inactif : arrêt du renouvellement ou restitution.
- Import automatique NetBox → Icinga Director (NetBox seule source de vérité) : piste v2.
- Surcouche MCP / portail, synchro LDAP/AD (groupes OpenProject = édition Enterprise), Semaphore UI : plus tard.
- Autres cas : arrivée/départ collaborateur, mise en prod, renouvellements (certifs, domaines, MAJ sécu), changement d'infra, reporting temps/facturation.

## 11. État d'avancement (à mettre à jour avant chaque commit)

Sert à interrompre puis reprendre le travail. Branche en cours : `feat/add_workflows` (`feat/project_init` fusionnée dans `main`).

**Fait**
- `CLAUDE.md` : langue (code en anglais, commentaires et docs en français), commentaires détaillés.
- `.gitignore` (`.env`, `reports/`, Python, `.idea/`).
- Étape 1, partie 1 : `demo/docker-compose.yml` avec OpenProject 18, NetBox v4.7 (+ worker, PostgreSQL, 2 Valkey), Passbolt CE 5.19 (+ MariaDB), BookStack v26.12 (+ MariaDB) et le conteneur `ansible` (`demo/ansible-runner/Dockerfile`). Secrets internes dans `demo/.env` (modèle : `demo/.env.example`). Tous les services passent `healthy`, les 4 UI répondent en HTTP 200. Lancement décrit dans le README.
- Étape 1, partie 2 : Icinga dans le compose, en images officielles : `icinga2` 2.16 (maître, API 5665), `icingadb` 1.6 + `icingadb-redis` (Valkey), `icinga-db` (MariaDB avec les bases icingadb, icingaweb, director), `icingaweb2` 2.14 (modules Icinga DB Web + Director, configurés par variables d'environnement) sur le port 8083, et `director-init` (une seule exécution : migrations, kickstart, premier déploiement). Scripts du banc dans `demo/icinga/`. Vérifié : connexion Icinga Web OK, API REST Director OK (zones importées), déploiement Director OK.
- Étape 1, partie 3 : jetons d'API OpenProject, NetBox et BookStack dans `.env`, chacun vérifié par un appel à son API.
- Étape 1, partie 4 : compte admin Passbolt `admin@example.com` créé en CLI et activé dans le navigateur (commande dans le README). Phrase de passe connue de l'utilisateur seulement, jamais stockée dans le repo. **Étape 1 terminée.**
- Étape 2, partie 1 (mise en place Python) : `pyproject.toml` (hatchling ; httpx, typer, pydantic-settings), `ops/config.py` (pydantic-settings, `.env` à la racine, secrets en `SecretStr`), `ops/cli.py` (Typer). Le conteneur `ansible` installe ops en mode éditable au démarrage (`ops --help` sert de healthcheck). `.env.example` à la racine contient les URL vues depuis le réseau du banc ; `demo/create-api-tokens.sh` crée `.env` depuis ce modèle et remplace les `changeme` (y compris le mot de passe Director).
- Étape 2, partie 2 : connecteurs `ops/connectors/` openproject, netbox, bookstack, icinga (Director), chacun avec `build_client()` et `ping()` ; commande `ops ping <outil>`. Vérifié depuis le conteneur `ansible` : les 4 pings OK, un jeton invalide donne un échec lisible (code 1) sans afficher de secret.

- Étape 2, partie 3 (risques de la section 7, objets de test supprimés ensuite) :
  - n° 1, fiche client : wiki non écrivable par l'API → description du projet OpenProject (ADR 0008) ;
  - n° 2, Passbolt : compte dédié créé sans navigateur (ADR 0011), connexion JWT et chiffrement faits par ops, ressources v5 (ADR 0013, remplace 0012) ; `ops ping passbolt` OK, création + relecture d'un secret testée ;
  - n° 3, Director : `POST /director/host` (template puis host) → 201, `POST /director/config/deploy` → 200, host visible dans l'API Icinga 2 ;
  - n° 4, webhook : `icinga2` joint les autres conteneurs par leur nom → service `ops-webhook` à l'étape 5 (ADR 0010).
- **Étape 2 terminée** : les 5 `ops ping` passent depuis le conteneur `ansible`.
- Étape 3, partie 1 : `demo/seed.py` (idempotent, lancé dans le conteneur `ansible`, réutilise les connecteurs) : OpenProject (utilisateurs `cp.demo` et `admin.sys`, projet vide « Boulangerie Martin » / `boulangerie-martin` dont ils sont membres), NetBox (site `datacenter-demo`, type de cluster `proxmox`, cluster `cluster-demo`, champs personnalisés de VM `application` et `passbolt_link`), Director (templates `web`, `bdd`, `mutualise` avec `dummy`, ADR 0014, puis déploiement). Vérifié : 1re exécution crée tout, relance ne crée rien.
- Étape 3, partie 2 : ossature des actions (`ops/actions/` : `errors.py`, `dry_run.py`, `read/find_project.py`) et action `write/store_secret.py` + `ops secret store <projet> <nom> --username --uri [--dry-run]` (mot de passe sur stdin). Dossier Passbolt par client partagé avec l'admin sys (ADR 0015). Nouvelles clés de config : `NETBOX_PUBLIC_URL`, `NETBOX_CLUSTER`, `PASSBOLT_SHARE_WITH_USERNAME`, `ICINGA_WEB_PUBLIC_URL`. Vérifié : dry-run, création (dossier + secret, permissions et secret chiffré pour ops et admin en base), relance sans doublon, projet inconnu → erreur claire.
- Étape 3, partie 3 : action `write/create_vm.py` + `ops vm create <projet> <vm> --application [--dry-run]` ; lecture `read/find_client_secrets_link.py` (lien du dossier Passbolt du client, retrouvé par son nom : pas de valeur à faire passer entre commandes). Client = tenant NetBox (slug = identifiant du projet), créé si absent ; VM dans `NETBOX_CLUSTER`, statut actif, champs `application` et `passbolt_link`. Vérifié : dry-run, création, relance sans doublon, contenu NetBox.
- Étape 3, partie 4 : action `write/create_host.py` + `ops host create <projet> <host> --address --vm-type web|bdd --hosting-mode dedicated|shared [--dry-run]`. Template = `mutualise` en mutualisé, sinon le type de VM. Variables du host : `openproject_project` et `client_name` (serviront au webhook du WF 3). Déploiement Director après création seulement. Vérifié : dry-run (dédié et mutualisé), création, relance sans doublon, host UP dans Icinga 2 (« VM simulée (web) »).
- Étape 3, partie 5 : action `write/update_client_sheet.py` + `ops client-sheet update <projet> [--dry-run]`. La fiche est **calculée** (pas de paramètres) : VM du tenant dans NetBox (lien, application, statut), lien d'état Icinga si le host est supervisé, lien du dossier Passbolt ; écrite dans la description du projet seulement si elle change. Vérifié : dry-run (affiche la fiche), écriture, relance sans écriture, Markdown rendu en HTML (tableau + liens).
- Étape 3, partie 6 : action `write/create_task.py` + `ops task create <projet> <titre> --summary --spent-hours --assignee [--dry-run]` : tâche du 1er type du projet, 1er statut fermé (« Clôturé »), datée du jour, assignée, récapitulatif en description, temps saisi au nom de l'assigné et rattaché à la tâche. Doublon détecté par titre exact, statuts fermés inclus. Nouvelle clé `OPENPROJECT_PUBLIC_URL`. Vérifié : dry-run, création (Clôturé, Alex Système, PT30M), relance sans doublon, assigné inconnu → erreur claire.
- Étape 3, partie 7 : tests unitaires `tests/` (pytest, dépendance optionnelle `test`, installée par le conteneur `ansible`) : 18 tests, connecteurs mockés, config factice (le vrai `.env` n'est pas lu) — choix du template, durée ISO, fiche client, pas d'écriture en dry-run ni sur objet existant. Commandes du WF 1 et des tests dans le README.
- **Étape 3 terminée** : 5 actions d'écriture du WF 1 avec `--dry-run` et idempotence, testées à la main sur le banc et par tests unitaires.

- Étape 4 : `ansible/ansible.cfg` (inventaire localhost), rôle `ansible/roles/ops_sync` (defaults + tasks : 5 appels `ops` en `argv`, mot de passe sur stdin en `no_log`, `--check` ⇒ `--dry-run`, compte rendu final) et playbook `ansible/new_client.yml` (contrôle des paramètres, IP simulée stable dérivée du nom, mot de passe root généré, rapport `reports/<date>_create_vm_<vm>.txt` rendu au propriétaire du repo, puis `include_role: ops_sync`). Contrat du rôle : ADR 0016. Seed : 2e client vierge « Fromagerie Dupont » (`fromagerie-dupont`). Vérifié sur `fromagerie-dupont` vierge : `--check` n'écrit rien (ops en dry-run, pas de rapport) ; exécution réelle → secret Passbolt partagé, VM NetBox, host Icinga, fiche client, tâche clôturée 0,5 h, rapport ; relance → « rien à faire » partout (seul le rapport est réécrit).
- **Étape 4 terminée** : critères de la section 9 atteints pour le WF 1 (un seul playbook depuis un projet vide, greffe en 3 lignes, dry-run, pas de doublon, pas de secret en clair).

**Reste à faire, hors étape en cours** : heure des rapports simulés en UTC (fuseau du conteneur `ansible`), notée dans les limites du README.

- Étape 5 : webhook `ops/webhook.py` (FastAPI, `POST /alerts/icinga`, jeton Bearer, corps en formulaire) dans le service compose `ops-webhook` (port 8000, non exposé). Actions `ops/actions/alert.py` (alerte + fichier d'état), `write/open_alert_task.py` (tâche « Panne : … » assignée à `ALERT_ASSIGNEE_LOGIN`, description client / host / sonde / état / message / lien Icinga) et `write/comment_alert_recovery.py` (commentaire, sans clôture). Icinga : `demo/icinga/notify-ops.sh` + `ops-notifications.conf` (règle sur les hosts qui ont `openproject_project`, rappel 1 min). Panne de démo : `demo/simulate-outage.sh <host> [--recover]`. Nouvelles clés : `ALERT_ASSIGNEE_LOGIN` (.env), `OPS_WEBHOOK_TOKEN` (demo/.env). ADR 0017 à 0020. 27 tests unitaires. Vérifié sur `vm-web-fd01` : panne → une tâche (Nouveau, Alex Système, Fromagerie Dupont) ; rappel 1 min plus tard → « déjà suivie » ; retour UP → commentaire, état vidé ; jeton absent ou faux → 401.
- **Étape 5 terminée** : critère « une panne = une seule tâche, retour OK = commentaire » atteint.

- Correctif (trouvé en répétant le scénario) : `ops client-sheet update` échouait (NetBox 400) pour un client sans tenant NetBox, donc `ansible-playbook --check` échouait sur un client vierge. Le tenant est maintenant cherché d'abord : absent ⇒ aucun serveur. Test unitaire ajouté (28 tests).

- Étape 6 : `demo/SCENARIO.md` (préparation, puis 9 temps sur ≈ 10-11 min : problème, point de départ, greffe en 3 lignes, `--check`, exécution, tour des outils, relance sans doublon, panne et retour à la normale, conclusion ; tableau de dépannage). Client de démo **Garage Lambert** (`garage-lambert`, VM `vm-web-gl01`), créé à la main dans OpenProject pendant la préparation, comme le ferait le CP. Répété sur des projets jetables (`repetition-scenario`, `repetition-scenario-2`, restés sur le banc) : playbook ≈ 15 s, tâche de panne en ≈ 6 s. Lien vers le scénario en tête du README.
- **Étape 6 terminée.**

- Étape 7, WF 4 : playbook `ansible/deactivate_client.yml -e project=<id>`.
  - Lecture `ops vm list <projet>` (JSON). Le mode d'hébergement est déduit du template Director (ADR 0022).
  - Arrêt simulé de l'hébergement, pour les VM pas encore offline seulement : snapshot puis extinction en dédié, coupure du vhost en mutualisé. Un rapport `reports/<date>_deactivate_<vm>.txt` est écrit.
  - Commandes appelées dans l'ordre, une par outil et à l'échelle du client : `ops vm offline`, `ops host disable` (désactivation Director puis déploiement), `ops secret archive` (dossier client déplacé dans « Archives », partagé avec l'admin seul, ADR 0023), `ops client mark-inactive` (champ NetBox `inactive_since`, ADR 0021), `ops client-sheet update` (bandeau « Client inactif depuis le … », host désactivé = non supervisé), `ops task create`, puis `ops client archive` en dernier.
  - Code : lecture partagée `read/find_client_inventory.py` (tenant + VM, reprend le correctif du tenant absent) ; nouveaux appels `update_object` (NetBox), `disable_host` (Director), `move_folder` (Passbolt) et `archive_project` (OpenProject).
  - Seed : champ `inactive_since` sur les tenants.
  - `ops task create` sur un projet archivé répond « rien à faire » : OpenProject refuse d'en lister les tâches (403), et la tâche du WF 4 est créée avant l'archivage.
  - Bonus dans `SCENARIO.md`. 32 tests unitaires.
  - Vérifié sur `repetition-scenario` :
    - `--check` n'écrit rien ;
    - exécution réelle : VM offline, host absent d'Icinga 2 (404), dossier rangé dans « Archives » pour ops comme pour l'admin (vérifié en base), client inactif, fiche avec bandeau, tâche clôturée de 0,25 h, projet archivé ;
    - relance : « rien à faire » partout.
- **WF 4 terminé.**

- Étape 7, WF 2 cas 3 : playbook `ansible/htaccess.yml -e project=<id> -e task=<n°> -e site=<URL>`.
  - Paramètre `site` ajouté au brief (ADR 0024).
  - Étapes : mot de passe généré en `no_log` ; `ops secret store` (« htaccess <site> », sur stdin) ; htaccess simulé et rapport `reports/<date>_htaccess_<projet>_<tâche>.txt`, uniquement si le secret vient d'être créé ; puis `ops task close`.
  - Nouvelle action `write/close_task.py` + `ops task close <projet> <n°> --comment --spent-hours --assignee [--dry-run]` : refuse une tâche d'un autre client ; commentaire, puis temps, puis statut fermé (lockVersion relu) ; une tâche déjà fermée n'est pas touchée.
  - 35 tests unitaires.
  - Vérifié sur `fromagerie-dupont` : `--check` n'écrit rien ; exécution réelle (secret Passbolt, rapport, tâche 44 clôturée avec PT15M) ; relance sans effet ; tâche inconnue ou d'un autre client → erreur claire.
  - Bug corrigé en route : le lien du commentaire pointait sur le site au lieu de Passbolt. Le commentaire de la tâche 44 garde ce mauvais lien ; la tâche 45, refaite après correction, a le bon.
- **Étape 7 terminée** (WF 4 et WF 2 cas 3). Les cas 1 et 2 du WF 2 (`ops tache maj`, `ops doc ecrire` pour Claude Code via BookStack) restent à faire si besoin.

- README : section « Hors périmètre et questions en suspens ». Elle reprend la section 10 du brief (dont la surcouche MCP), les cas 1 et 2 du WF 2 et les limites connues du POC, avec leurs ADR.

- Relecture d'ensemble de la branche :
  - pas de bug trouvé dans le code ;
  - aucun secret dans l'historique git (`.env`, clé Passbolt, phrase de passe, valeurs des jetons) ;
  - docstrings présentes partout dans `ops/` ;
  - correction : le README utilisait une commande inexistante (`generate-password`), remplacée par `openssl rand -base64 18` (vérifié dans le conteneur).

- Décision : pas de docstring sur les fonctions de test, leur nom suffit (ADR 0025, exception ajoutée au `CLAUDE.md`).

- WF 4 : supervision Icinga désactivée **avant** l'arrêt de l'hébergement, pour qu'aucune tâche de panne ne s'ouvre entre les deux (ADR 0026, écart avec l'ordre du brief). Playbook et README mis à jour. Vérifié par `--check` sur `fromagerie-dupont` : `ops host disable` passe en premier, rien n'est écrit.

- Nom de VM unique, tous clients confondus (ADR 0027) : `ops vm create` refuse un nom déjà pris par la VM d'un autre client (ou sans client) au lieu de répondre « rien à faire ». 38 tests unitaires. Vérifié sur le banc en dry-run : `vm-web-fd01` refusée pour `boulangerie-martin` (code 1), « rien à faire » pour `fromagerie-dupont`.

- Libellés OpenProject de la préparation de `SCENARIO.md`, vérifiés dans le code et les traductions d'OpenProject 18 du banc (admin en français) : l'admin peut créer portefeuille, programme et projet, donc le bouton est **+ Ajouter → Projet** (corrigé) ; **Membres → + Membre** et le rôle « Membre » étaient justes.

- Section 9 : les 8 critères cochés. Pour les 16 Go, le banc complet occupe ≈ 4 Gio (mesuré par `docker stats` sur une machine de 31 Go), mais il n'a pas été lancé sur une machine de 16 Go.

- WF 2, cas 1 et 2, partie 1 : action `write/update_task.py` + `ops task update <projet> <n°> --comment [--spent-hours --assignee] [--status] [--dry-run]` (ADR 0028) ; lecture des commentaires d'une tâche dans le connecteur OpenProject. 45 tests unitaires. Vérifié sur la tâche 40 de `fromagerie-dupont` : dry-run, mise à jour réelle (commentaire, 0,25 h, « En cours »), relance « rien à faire », statut inconnu → erreur avec la liste des statuts.

- WF 2, cas 1 et 2, partie 2 : action `write/write_doc_page.py` + `ops doc write <projet> <titre> [--dry-run]`, Markdown sur l'entrée standard (ADR 0029). Un livre BookStack par client (nom du projet), page retrouvée par son titre : créée, mise à jour (révision conservée) ou laissée telle quelle si identique. Nouvelle clé `BOOKSTACK_PUBLIC_URL` (liens `/link/<id>`). README : section WF 2 cas 1 et 2, retirée du hors périmètre. 49 tests unitaires. Vérifié sur `fromagerie-dupont` : dry-run, création (livre + page), relance « rien à faire », modification (2 révisions), projet inconnu → code 1, contenu vide → code 2.
- **WF 2, cas 1 et 2 terminés.**

**Prochaine étape : aucune prévue, à décider.**

**Décisions** : toutes tracées dans [`docs/adr/`](docs/adr/README.md), un fichier par décision (y compris les décisions remplacées). Organisation du travail : une même branche `feat/project_init` pour le banc, la mise en place des outils et les étapes 2 à 5.
