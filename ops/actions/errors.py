"""Erreurs métier des actions, avec un message en français destiné à l'utilisateur."""


class ActionError(Exception):
    """Une action ne peut pas aboutir pour une raison métier (projet introuvable…)."""
