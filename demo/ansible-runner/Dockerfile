# Machine d'automatisation de la démo : Python + Ansible.
# La CLI « ops » est installée au démarrage du conteneur, depuis le repo monté
# (voir la commande du service ansible dans docker-compose.yml).
FROM python:3.14-slim

# Client SSH et Git : utilisés par Ansible et pour les playbooks existants.
# GnuPG : génère la clé du compte Passbolt d'ops (demo/create-passbolt-account.sh).
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssh-client git gnupg curl \
    && rm -rf /var/lib/apt/lists/*

# CLI officielle de Passbolt : elle gère l'authentification GPG et le
# chiffrement des secrets côté client, qu'ops n'a donc pas à réécrire.
ARG GO_PASSBOLT_CLI_VERSION=0.5.3
RUN curl -fsSL -o /tmp/go-passbolt-cli.deb \
        "https://github.com/passbolt/go-passbolt-cli/releases/download/v${GO_PASSBOLT_CLI_VERSION}/go-passbolt-cli_${GO_PASSBOLT_CLI_VERSION}_linux_amd64.deb" \
    && apt-get install -y /tmp/go-passbolt-cli.deb \
    && rm /tmp/go-passbolt-cli.deb

# Pas de fichiers .pyc : le repo de l'hôte est monté dans le conteneur et ne
# doit pas se remplir de caches appartenant à root.
ENV PYTHONDONTWRITEBYTECODE=1

# ansible-core suffit : seuls les modules intégrés (ansible.builtin) sont utilisés.
RUN pip install --no-cache-dir "ansible-core>=2.22,<2.23"
