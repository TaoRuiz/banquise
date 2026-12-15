"""CLI « ops » : fait communiquer les outils d'exploitation sans ressaisie.

Organisation du paquet :
  - config      : URL et jetons d'API, lus depuis l'environnement ou .env ;
  - connectors  : un module par outil, appels HTTP bruts, sans logique métier ;
  - cli         : point d'entrée de la commande `ops`.
"""
