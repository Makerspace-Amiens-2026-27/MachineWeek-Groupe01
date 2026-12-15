---
layout: default
nav_order: 2
title: Objectifs du projet
---

# Objectifs du projet

{: .note-title }
>Machine Week
>
> Le but du projet est de partir d'un petite fraise a commande numérique de la marque VEVOR, et de la transformer en machine qui joue au morpion avec un autre utilisateur. 


## Contexte

{: .highlight }
> Le projet est dans le cadre d'un échange entre les bachelor SNTI d'Unilasalle AMIENS, et les Bachelors AGRITEC d'Unilasalle BEAUVAIS

## Problème et public cible

{: .highlight }
> A la fin du projet le but est d'avoir une machine capable de jouer au morpion en autonomie avec une personne, avec des temps de réponse adapté et une capacité de jouer correctement

## Cahier des charges

{: .a_modifier }
> Listez les fonctions attendues avec des critères **mesurables** :
> **FP** pour une fonction principale (ce que le projet doit faire),
> **FC** pour une fonction contrainte (ce à quoi il doit s'adapter).
> Flexibilité : de F0 (impératif) à F3 (négociable). Exemple :

| Fonction | Critère | Niveau attendu | Flexibilité |
|---|---|---|---|
| FP1 : trier les déchets | Taux de tri correct | ≥ 80 % sur 20 essais | F1 |
| FP2 : informer le visiteur | Lisibilité du panneau | Lisible à 2 m | F2 |
| FC1 : s'alimenter | Autonomie sur batterie | ≥ 4 h | F0 |
| FC2 : s'intégrer au tapis | Largeur | ≤ 1 m | F0 |

Un diagramme **FAST** aide à passer d'une fonction du cahier des charges aux
solutions possibles :

```mermaid
graph LR
    A[FP1 : trier les déchets] --> B[Détecter le type de déchet]
    B --> C1[Capteur de couleur]
    B --> C2[Vision par caméra]
    B --> C3[Tri par poids]
    C1 --> D[Solution retenue]
```