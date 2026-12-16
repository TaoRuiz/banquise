# Décisions d'architecture (ADR)

Un fichier par décision, numéroté dans l'ordre. Une décision remplacée n'est
pas supprimée : son statut passe à « Remplacée par NNNN ».

Modèle : Statut, Contexte, Décision, Conséquences (quelques lignes chacun).

| N° | Décision | Statut |
|---|---|---|
| [0001](0001-ansible-runs-in-demo-container.md) | Ansible et la CLI ops tournent dans un conteneur du banc | Acceptée |
| [0002](0002-bookstack-starts-with-the-bench.md) | BookStack démarre avec le banc | Acceptée |
| [0003](0003-passbolt-over-http-on-the-bench.md) | Passbolt servi en HTTP sur le banc | Acceptée |
| [0004](0004-icinga-with-icingadb-and-director.md) | Icinga en Docker avec Icinga DB et Director | Acceptée |
| [0005](0005-bench-secrets-and-ops-env.md) | Secrets du banc et accès API d'ops dans deux `.env` générés | Acceptée |
| [0006](0006-compose-wait-instead-of-wait-script.md) | `docker compose up --wait` au lieu d'un script d'attente | Acceptée |
| [0007](0007-tools-called-by-service-name.md) | ops appelle les outils par leur nom de service | Acceptée |
| [0008](0008-client-sheet-is-openproject-project-description.md) | La fiche client est la description du projet OpenProject | Acceptée |
| [0009](0009-director-accessed-with-icingaadmin.md) | Director appelé avec le compte `icingaadmin` | Acceptée (provisoire) |
| [0010](0010-webhook-in-dedicated-compose-service.md) | Le webhook tourne dans un service compose dédié | Acceptée (réalisée à l'étape 5) |
| [0011](0011-dedicated-passbolt-account-without-browser.md) | Compte Passbolt dédié à ops, créé sans navigateur | Acceptée |
| [0012](0012-passbolt-via-go-passbolt-cli.md) | Passbolt via go-passbolt-cli | Remplacée par 0013 |
| [0013](0013-passbolt-native-encryption.md) | Passbolt : connexion et chiffrement faits par ops | Acceptée |
| [0014](0014-simulated-host-checks-with-dummy.md) | Contrôles de host simulés avec la commande Icinga `dummy` | Acceptée |
| [0015](0015-client-secrets-folder-shared-with-sysadmin.md) | Un dossier Passbolt par client, partagé avec l'admin sys | Acceptée |
| [0016](0016-ops-sync-role-contract.md) | Contrat du rôle Ansible `ops_sync` | Acceptée |
| [0017](0017-alert-deduplication-state-file.md) | Anti-doublon des pannes par fichier d'état | Acceptée |
| [0018](0018-webhook-token-and-form-body.md) | Webhook protégé par jeton, notification envoyée en formulaire | Acceptée |
| [0019](0019-icinga-notifications-outside-director.md) | Notifications Icinga vers ops définies hors Director | Acceptée |
| [0020](0020-simulated-outage-through-icinga-api.md) | Panne de démo provoquée par l'API Icinga | Acceptée |
| [0021](0021-client-inactivity-date-in-netbox.md) | Date d'inactivité du client stockée dans NetBox | Acceptée |
| [0022](0022-hosting-mode-read-from-director-template.md) | Mode d'hébergement déduit du template Director | Acceptée |
| [0023](0023-passbolt-archives-folder.md) | Secrets d'un client inactif rangés dans « Archives » | Acceptée |
| [0024](0024-htaccess-playbook-contract.md) | Contrat du playbook htaccess (WF 2, cas 3) | Acceptée |
| [0025](0025-test-functions-without-docstring.md) | Pas de docstring sur les fonctions de test | Acceptée |
| [0026](0026-wf4-monitoring-disabled-first.md) | WF 4 : supervision désactivée avant l'arrêt de l'hébergement | Acceptée |
| [0027](0027-vm-name-unique-across-clients.md) | Nom de VM unique, tous clients confondus | Acceptée |
| [0028](0028-task-update-contract.md) | Contrat de `ops task update` (WF 2, cas 1 et 2) | Acceptée |
| [0029](0029-doc-write-contract.md) | Contrat de `ops doc write` (WF 2, cas 1 et 2) | Acceptée |
