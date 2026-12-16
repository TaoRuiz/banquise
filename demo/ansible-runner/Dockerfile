# Machine d'automatisation de la démo : Python + Ansible.
# La CLI « ops » est installée au démarrage du conteneur, depuis le repo monté
# (voir la commande du service ansible dans docker-compose.yml).
FROM python:3.14-slim

# Client SSH et Git : utilisés par Ansible et pour les playbooks existants.
# GnuPG : génère la clé du compte Passbolt d'ops (demo/create-passbolt-account.sh)
# et chiffre les secrets envoyés à Passbolt (python-gnupg pilote ce binaire).
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssh-client git gnupg \
    && rm -rf /var/lib/apt/lists/*

# Pas de fichiers .pyc : le repo de l'hôte est monté dans le conteneur et ne
# doit pas se remplir de caches appartenant à root.
ENV PYTHONDONTWRITEBYTECODE=1

# ansible-core suffit : seuls les modules intégrés (ansible.builtin) sont utilisés.
RUN pip install --no-cache-dir "ansible-core>=2.22,<2.23"
