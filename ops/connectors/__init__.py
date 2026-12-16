"""Connecteurs : un module par outil, appels HTTP bruts, sans logique métier.

Chaque module expose au minimum `ping()`, qui vérifie l'URL et l'accès API
en un seul appel authentifié, et renvoie une description courte en français.
"""
