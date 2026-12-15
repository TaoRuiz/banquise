# 0021 : Date d'inactivité du client stockée dans NetBox

- **Statut** : Acceptée (2026-12-15)

## Contexte

Le WF 4 doit afficher « Inactif depuis le … » dans la fiche client. Or la
fiche est une vue calculée (ADR 0008) : relancer `ops client-sheet update`
écraserait un texte ajouté à la main.

## Décision

- Champ personnalisé NetBox `inactive_since` (date) sur les tenants, créé
  par le seed, renseigné par `ops client mark-inactive`.
- La fiche client lit ce champ et affiche le bandeau
  « Client inactif depuis le JJ/MM/AAAA ».
- La date déjà renseignée n'est jamais réécrite : c'est la vraie date de
  mise en inactivité, même si le playbook est rejoué.

## Conséquences

- NetBox reste la source de vérité de l'inventaire, état du client compris.
- Remettre un client en activité = vider ce champ (non automatisé).
