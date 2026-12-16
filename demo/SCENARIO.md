# Scénario de démo (≈ 10 min)

Objectif : montrer que les outils d'exploitation se parlent **sans aucune
ressaisie**, et que l'automatisation se greffe aux playbooks existants en
3 lignes.

Client de la démo : **Garage Lambert** (`garage-lambert`), VM `vm-web-gl01`.
Toutes les commandes se lancent depuis le dossier `demo/`.

---

## Préparation (avant la démo, ≈ 10 min)

1. Banc démarré et données de départ en place (première fois : voir le
   README pour les jetons d'API et le compte Passbolt) :

   ```bash
   cd demo
   docker compose up -d --build --wait
   docker compose exec ansible python demo/seed.py
   for tool in openproject netbox bookstack icinga passbolt; do docker compose exec ansible ops ping $tool; done
   ```

2. Créer le projet du client dans OpenProject, comme le fait le chef de
   projet (c'est le seul geste manuel du processus) :
   - connecté en `admin`, **Projets → + Ajouter → Projet**, nom « Garage Lambert »
     (identifiant `garage-lambert`), sans rien d'autre ;
   - dans le projet, **Membres → + Membre** : Alex Système (`admin.sys`),
     rôle « Membre ».

3. Ouvrir et connecter les onglets du navigateur (identifiants : README) :

   | Onglet | URL |
   |---|---|
   | OpenProject | http://localhost:8080/projects/garage-lambert |
   | NetBox | http://localhost:8000/virtualization/virtual-machines/ |
   | Passbolt | http://localhost:8082 (extension déverrouillée) |
   | Icinga Web 2 | http://localhost:8083/icingadb/hosts |

4. Dans le terminal (dossier `demo/`), préparer les commandes :

   ```bash
   PLAYBOOK="docker compose exec -w /workspace/ansible ansible ansible-playbook new_client.yml"
   PARAMS="-e project=garage-lambert -e vm_name=vm-web-gl01 -e vm_type=web -e hosting_mode=dedicated -e application=https://garage-lambert.fr"
   ```

> Pour une répétition, utiliser un autre client et un autre nom de VM :
> rien n'est jamais supprimé, un client déjà servi répondrait « rien à faire ».

---

## 1. Le problème (0:00 → 1:00)

À dire : aujourd'hui, une mise en service passe par 5 outils. Le playbook
crée la VM, puis quelqu'un recopie l'adresse dans NetBox, le mot de passe
dans Passbolt, le host dans Icinga, la fiche client et le temps passé dans
OpenProject. C'est long, et chaque recopie est une erreur possible.

## 2. Le point de départ (1:00 → 2:00)

- **OpenProject** : le projet « Garage Lambert » est vide (pas de
  description, pas de tâche).
- **NetBox** : aucune VM `vm-web-gl01`.
- **Icinga Web** : aucun host `vm-web-gl01`.

## 3. La greffe dans un playbook existant (2:00 → 3:00)

```bash
tail -4 ../ansible/new_client.yml
```

À montrer : ces 3 lignes (`include_role: ops_sync`) suffisent. Le rôle
reprend les variables que le playbook a déjà (`project`, `vm_name`…) ; le
playbook déclare seulement les secrets qu'il a générés.

## 4. Ce qui serait fait, sans rien écrire (3:00 → 4:00)

```bash
$PLAYBOOK --check $PARAMS
```

À montrer : le compte rendu final, une ligne `[dry-run]` par outil.
Rafraîchir OpenProject : toujours vide.

À noter : en dry-run, chaque étape voit l'état actuel des outils. La fiche
client prévue affiche donc encore « aucun serveur », et la VM prévue n'a
pas de lien Passbolt : les étapes précédentes n'ont rien écrit.

## 5. La mise en service (4:00 → 5:00)

```bash
$PLAYBOOK $PARAMS
```

À montrer pendant l'exécution (≈ 15 s) : la tâche du mot de passe affiche
`censored due to no_log`. Puis le compte rendu final : un lien par outil.

## 6. Le tour des outils (5:00 → 7:30)

Suivre les liens du compte rendu :

1. **Passbolt** : dossier « Garage Lambert », secret « SSH root
   vm-web-gl01 », partagé avec l'admin. C'est le seul endroit où le mot de
   passe existe.
2. **NetBox** : VM `vm-web-gl01`, client Garage Lambert, cluster, champ
   *Application*, et champ *Secrets (Passbolt)* : un lien, pas un mot de
   passe.
3. **Icinga Web** : host `vm-web-gl01` supervisé et UP, avec le template
   `web`.
4. **OpenProject**, page d'accueil du projet : la fiche client (serveur,
   application, lien vers la supervision, lien vers les secrets).
5. **OpenProject**, tâches (filtre « Tous » pour voir les tâches
   clôturées) : « Mise en service de vm-web-gl01 », clôturée, assignée à
   Alex Système, 0,5 h de temps passé, récapitulatif en description.

Montrer aussi le rapport de l'infra simulée, sans mot de passe :

```bash
cat ../reports/*vm-web-gl01*
```

## 7. On relance : aucun doublon (7:30 → 8:00)

```bash
$PLAYBOOK $PARAMS
```

À montrer : « rien à faire » pour chaque outil.

## 8. Une panne (8:00 → 10:30)

```bash
./simulate-outage.sh vm-web-gl01
```

1. **Icinga Web** : `vm-web-gl01` passe DOWN (rouge).
2. **OpenProject** : nouvelle tâche « Panne : contrôle du host sur
   vm-web-gl01 », assignée à Alex Système, avec le client, le message
   d'Icinga et un lien vers la supervision. Elle arrive en quelques
   secondes.
3. La panne dure, et Icinga relance la notification chaque minute :

   ```bash
   docker compose logs -f ops-webhook
   ```

   Attendre la ligne « déjà suivie : rien à faire » (au plus 1 min), puis
   `Ctrl+C`. Il y a toujours une seule tâche.
4. Fin de la panne :

   ```bash
   ./simulate-outage.sh vm-web-gl01 --recover
   ```

   **Icinga Web** : UP. **OpenProject** : un commentaire « Retour à la
   normale » sur la tâche, qui reste ouverte. L'admin sys la clôture
   lui-même, avec son temps et la cause.

## 9. Conclusion (10:30 → 11:00)

- Un seul playbook, zéro ressaisie, 5 outils à jour.
- Aucun secret en clair : ni en argument, ni dans les logs, NetBox ou
  OpenProject ; seulement des liens Passbolt.
- Rejouable sans risque, et `--check` montre tout avant d'agir.
- Les choix techniques sont tracés dans `docs/adr/`.

## Bonus : le client s'en va (+2 min, si le temps le permet)

À faire en dernier : le projet du client sera archivé.

```bash
docker compose exec -w /workspace/ansible ansible ansible-playbook deactivate_client.yml --check -e project=garage-lambert
docker compose exec -w /workspace/ansible ansible ansible-playbook deactivate_client.yml -e project=garage-lambert
```

À montrer :

- **NetBox** : la VM est `Offline`, et le client a la date « Inactif depuis ».
- **Icinga Web** : `vm-web-gl01` n'est plus supervisé. Si la supervision était restée active, éteindre la VM aurait ouvert une tâche de panne (WF 3).
- **Passbolt** : le dossier « Garage Lambert » est rangé dans « Archives ».
- **OpenProject** : le projet est archivé, et sa fiche affiche « Client inactif depuis le … ». La tâche de mise en inactivité a été clôturée juste avant l'archivage.

---

## En cas de problème

| Symptôme | Vérification |
|---|---|
| Une commande `ops` échoue | `docker compose exec ansible ops ping <outil>` |
| Pas de tâche de panne | `docker compose logs ops-webhook` ; le host doit avoir été créé par `ops host create` |
| « Projet introuvable » | identifiant exact du projet dans l'URL OpenProject |
| Erreur d'assignation dans OpenProject | `admin.sys` doit être membre du projet (préparation, point 2) |
