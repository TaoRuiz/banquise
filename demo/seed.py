"""Données de départ du banc de démo (à lancer une fois, rejouable sans risque).

Crée ce qui existe déjà dans l'entreprise avant le premier playbook :
  - OpenProject : un chef de projet, un admin sys, et deux projets clients
    (créés par le CP, vides) dont ils sont membres ;
  - NetBox : le site, le cluster où vivent les VM, et les champs personnalisés
    des VM (application, lien Passbolt) et des clients (inactif depuis) ;
  - Icinga Director : les templates de host web, bdd et mutualise.

Chaque objet est cherché avant d'être créé : relancer le script ne crée
aucun doublon.

Utilisation (depuis demo/) :
    docker compose exec ansible python demo/seed.py
"""

import secrets

import httpx

from ops.connectors import icinga, netbox, openproject

# Projets clients de la démo : (nom, identifiant). Deux clients pour pouvoir
# montrer le WF 1 sur un projet vierge même après des essais sur l'autre.
CLIENT_PROJECTS = [
    ("Boulangerie Martin", "boulangerie-martin"),
    ("Fromagerie Dupont", "fromagerie-dupont"),
]

# Utilisateurs OpenProject de la démo : (login, prénom, nom, rôle dans le projet).
DEMO_USERS = [
    ("cp.demo", "Camille", "Projet", "Administrateur du projet"),
    ("admin.sys", "Alex", "Système", "Membre"),
]

NETBOX_SITE = {"name": "Datacenter démo", "slug": "datacenter-demo"}
NETBOX_CLUSTER_TYPE = {"name": "Proxmox", "slug": "proxmox"}
NETBOX_CLUSTER_NAME = "cluster-demo"
NETBOX_VM_CUSTOM_FIELDS = [
    {"name": "application", "label": "Application", "type": "text"},
    {"name": "passbolt_link", "label": "Secrets (Passbolt)", "type": "url"},
]
# Date de mise en inactivité d'un client (WF 4), lue par la fiche client.
NETBOX_TENANT_CUSTOM_FIELDS = [
    {"name": "inactive_since", "label": "Inactif depuis", "type": "date"},
]

# Templates de host Icinga, un par type d'hébergement. Les VM sont simulées :
# la commande « dummy » renvoie toujours OK, sinon un vrai ping échouerait et
# déclencherait une alerte (WF 3) sur chaque host. La panne de démo est
# provoquée à part. max_check_attempts = 3 : alerte après 3 contrôles en échec.
ICINGA_HOST_TEMPLATES = ["web", "bdd", "mutualise"]


def find_first(elements: list[dict], key: str, value: str) -> dict | None:
    """Renvoie le premier élément dont `key` vaut `value`, sinon None."""
    return next((element for element in elements if element.get(key) == value), None)


def seed_openproject() -> None:
    """Crée les utilisateurs de démo et les projets clients, avec leurs membres."""
    with openproject.build_client() as client:
        roles = client.get("/api/v3/roles").json()["_embedded"]["elements"]
        users_with_role = [
            (find_or_create_user(client, login, first_name, last_name), find_first(roles, "name", role_name), login)
            for login, first_name, last_name, role_name in DEMO_USERS
        ]

        for project_name, project_identifier in CLIENT_PROJECTS:
            project = find_project(client, project_identifier)
            if project is None:
                project = client.post(
                    "/api/v3/projects",
                    json={"name": project_name, "identifier": project_identifier},
                ).raise_for_status().json()
                print(f"OpenProject : projet « {project_name} » créé")
            else:
                print(f"OpenProject : projet « {project_name} » déjà présent")

            for user, role, login in users_with_role:
                ensure_membership(client, project["id"], user["id"], role["id"], login)


def find_project(client: httpx.Client, identifier: str) -> dict | None:
    """Cherche un projet OpenProject par son identifiant."""
    response = client.get(f"/api/v3/projects/{identifier}")
    if response.status_code == 404:
        return None
    return response.raise_for_status().json()


def find_or_create_user(client: httpx.Client, login: str, first_name: str, last_name: str) -> dict:
    """Cherche un utilisateur par login, le crée s'il n'existe pas.

    Le mot de passe est aléatoire et n'est conservé nulle part : ces comptes
    servent à porter les tâches et les rôles, pas à se connecter.
    """
    login_filter = f'[{{"login":{{"operator":"=","values":["{login}"]}}}}]'
    matching_users = client.get("/api/v3/users", params={"filters": login_filter}).raise_for_status()
    existing_users = matching_users.json()["_embedded"]["elements"]
    if existing_users:
        print(f"OpenProject : utilisateur {login} déjà présent")
        return existing_users[0]
    user = client.post(
        "/api/v3/users",
        json={
            "login": login,
            "firstName": first_name,
            "lastName": last_name,
            "email": f"{login}@example.com",
            "admin": False,
            "status": "active",
            # Suffixe fixe : garantit majuscule, minuscule, chiffre et caractère
            # spécial, exigés par la politique de mot de passe d'OpenProject.
            "password": secrets.token_urlsafe(24) + "Aa1!",
        },
    ).raise_for_status().json()
    print(f"OpenProject : utilisateur {login} créé")
    return user


def ensure_membership(client: httpx.Client, project_id: int, user_id: int, role_id: int, login: str) -> None:
    """Rend l'utilisateur membre du projet avec ce rôle, s'il ne l'est pas déjà."""
    membership_filter = (
        f'[{{"project":{{"operator":"=","values":["{project_id}"]}}}},'
        f'{{"principal":{{"operator":"=","values":["{user_id}"]}}}}]'
    )
    memberships = client.get("/api/v3/memberships", params={"filters": membership_filter}).raise_for_status()
    if memberships.json()["total"] > 0:
        print(f"OpenProject : {login} déjà membre du projet")
        return
    client.post(
        "/api/v3/memberships",
        json={
            "_links": {
                "project": {"href": f"/api/v3/projects/{project_id}"},
                "principal": {"href": f"/api/v3/users/{user_id}"},
                "roles": [{"href": f"/api/v3/roles/{role_id}"}],
            }
        },
    ).raise_for_status()
    print(f"OpenProject : {login} ajouté au projet")


def find_or_create_netbox_object(client: httpx.Client, endpoint: str, lookup: dict, payload: dict) -> dict:
    """Cherche un objet NetBox avec les filtres `lookup`, le crée avec `payload` sinon."""
    results = client.get(endpoint, params=lookup).raise_for_status().json()["results"]
    if results:
        print(f"NetBox : {endpoint} {lookup} déjà présent")
        return results[0]
    created_object = client.post(endpoint, json=payload).raise_for_status().json()
    print(f"NetBox : {endpoint} {lookup} créé")
    return created_object


def seed_netbox() -> None:
    """Crée le site, le cluster et les champs personnalisés des VM."""
    with netbox.build_client() as client:
        site = find_or_create_netbox_object(
            client, "/api/dcim/sites/", {"slug": NETBOX_SITE["slug"]}, NETBOX_SITE
        )
        cluster_type = find_or_create_netbox_object(
            client, "/api/virtualization/cluster-types/", {"slug": NETBOX_CLUSTER_TYPE["slug"]}, NETBOX_CLUSTER_TYPE
        )
        find_or_create_netbox_object(
            client,
            "/api/virtualization/clusters/",
            {"name": NETBOX_CLUSTER_NAME},
            {
                "name": NETBOX_CLUSTER_NAME,
                "type": cluster_type["id"],
                "scope_type": "dcim.site",
                "scope_id": site["id"],
            },
        )
        for custom_field in NETBOX_VM_CUSTOM_FIELDS:
            find_or_create_netbox_object(
                client,
                "/api/extras/custom-fields/",
                {"name": custom_field["name"]},
                {**custom_field, "object_types": ["virtualization.virtualmachine"]},
            )
        for custom_field in NETBOX_TENANT_CUSTOM_FIELDS:
            find_or_create_netbox_object(
                client,
                "/api/extras/custom-fields/",
                {"name": custom_field["name"]},
                {**custom_field, "object_types": ["tenancy.tenant"]},
            )


def seed_icinga() -> None:
    """Crée les templates de host dans Director, puis déploie la configuration."""
    with icinga.build_director_client() as client:
        for template_name in ICINGA_HOST_TEMPLATES:
            if client.get("/host", params={"name": template_name}).status_code == 200:
                print(f"Icinga : template {template_name} déjà présent")
                continue
            client.post(
                "/host",
                json={
                    "object_name": template_name,
                    "object_type": "template",
                    "check_command": "dummy",
                    "max_check_attempts": "3",
                    "vars": {"dummy_state": 0, "dummy_text": f"VM simulée ({template_name})"},
                },
            ).raise_for_status()
            print(f"Icinga : template {template_name} créé")
        client.post("/config/deploy").raise_for_status()
        print("Icinga : configuration Director déployée")


if __name__ == "__main__":
    seed_openproject()
    seed_netbox()
    seed_icinga()
    print("Données de démo prêtes.")
