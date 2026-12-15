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

{: .highlight }
> Listez les fonctions attendues avec des critères **mesurables** :
> **FP** pour une fonction principale (ce que le projet doit faire),
> **FC** pour une fonction contrainte (ce à quoi il doit s'adapter).
> Flexibilité : de F0 (impératif) à F3 (négociable). Exemple :
> DELHOMMEAU Clement
>L’objectif de ce projet est de transformer une fraiseuse Vevor 3018 en machine pour jouer au morpion. Il faut donc remanier la Vevor en retirant la fraiseuse et créer un support pour y mettre un stylo bic 4 couleurs.
> 3 Objectif principaux :

- Jouer au morpion avec la machine et avoir une vrais concurence

- Prendre en main la machine et son logiciel Gcode et vérifier que toutes les informations qu’on lui envoi s’exécutent à la perfection

- Modéliser toutes les pièces que l’on à besoin tel qu’un porte stylo à l’aide de Fusion 360, Solidworks, OnShape

- Utiliser les machines tel que les imprimantes 3D et les découpeuses laser

| Besoin | Grille de 3 X 3 | Dessiner les symboles |  |
| Fonction principales | Marquages des cases | Choix du joueur |  |
| Contraite tehcnique | Réutiliser la structure de la fraiseuse | Précision suffisante pour ecrire dans la case choisie |  |
| Materiel nécessaires | Carte éléctronique | Pc avec UGS pour piloter la machine|  |

Voici un diagramme **FAST** qui permet de passer d'une fonction du cahier des charges aux solutions possibles :

```mermaid
graph LR
    A[Jouer au morpion ] --> B[Dessiner un morpion]
    B --> C1[Crayon a la place de la fraise]
    B --> C2[Vision par logiciel]
    B --> C3[Capacité a gagné]
    C1 --> D[Solution retenue]
```