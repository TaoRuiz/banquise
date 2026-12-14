# Machine d'automatisation de la démo : Python + Ansible.
# La CLI « ops » y sera installée plus tard, quand elle existera.
FROM python:3.14-slim

# Client SSH et Git : utilisés par Ansible et pour les playbooks existants.
RUN apt-get update \
    && apt-get install -y --no-install-recommends openssh-client git \
    && rm -rf /var/lib/apt/lists/*

# ansible-core suffit : seuls les modules intégrés (ansible.builtin) sont utilisés.
RUN pip install --no-cache-dir "ansible-core>=2.22,<2.23"
