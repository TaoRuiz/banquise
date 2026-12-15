# CLAUDE.md : projet POC `ops`

## Priorité sur le CLAUDE.md global

Pour ce projet, **les règles de langue et de commentaires ci-dessous remplacent exceptionnellement celles de mon CLAUDE.md principal (`~/.claude/CLAUDE.md`)**. En cas de conflit sur ces deux sujets, ce fichier gagne. Toutes les autres règles du CLAUDE.md principal restent valables.

## Commentaires

Le code est lu par des équipes françaises (devs, CP, admins sys) : il doit être **très bien commenté, en français**, même si les identifiants restent en anglais. Cela remplace la règle « presque aucun commentaire » du CLAUDE.md principal.
- Une docstring en tête de chaque module, et une docstring par fonction, méthode et classe : rôle, paramètres importants, valeur de retour, effets de bord (appel API, écriture de fichier).
- Exception : les fonctions de test (`test_…`) n'ont pas de docstring, leur nom explicite suffit. Les modules et fixtures de test gardent la leur.
- Des commentaires dans le code pour expliquer le **pourquoi** et les étapes d'un traitement : choix techniques, particularités d'une API, idempotence, dry-run, gestion des secrets.
- Mêmes règles pour Ansible (commentaires `#` dans les rôles et playbooks), le compose et les scripts shell.
- Rester clair et utile : ne pas paraphraser une ligne évidente.

## Langue

**En français :**
- les commentaires et docstrings dans le code ;
- le README, `demo/SCENARIO.md` et toute la documentation ;
- l'interface : messages et aide de la CLI, sorties console, logs lisibles par un humain, messages d'erreur, contenu écrit dans les outils (tâches OpenProject, fiche client, commentaires) ;
- les noms de tâches Ansible (`name:`) ;
- les messages de commit que tu me proposes (style Conventional Commits accepté : `feat: ajoute la création de host Icinga`).

**En anglais, comme d'habitude :**
- le code : noms de variables, fonctions, classes, modules, fichiers et dossiers ;
- les noms de commandes et options de la CLI, les routes du webhook, les clés de config et variables d'environnement, les variables et noms de rôles Ansible ;
- les noms de branches git.

## Traduction des identifiants du brief

`BRIEF.md` utilise des noms en français pour décrire l'architecture. Traduis-les en anglais dans le code, par exemple :

| Brief | Code |
|---|---|
| `connecteurs/` | `connectors/` |
| `actions/lecture/`, `actions/ecriture/` | `actions/read/`, `actions/write/` |
| `creer_tache`, `cloturer_tache` | `create_task`, `close_task` |
| `creer_vm`, `creer_host` | `create_vm`, `create_host` |
| `maj_fiche_client`, `stocker_secret`, `archiver_client` | `update_client_sheet`, `store_secret`, `archive_client` |
| `nouveau_client.yml`, `inactivite_client.yml` | `new_client.yml`, `deactivate_client.yml` |
| `reports/` | `reports/` |

Le rôle Ansible reste `ops_sync`. Garde un nommage cohérent pour le reste.

## Rappel

Le cahier des charges est dans `BRIEF.md` : lis-le avant de commencer et respecte l'ordre de construction (arrêt après chaque étape pour validation).
