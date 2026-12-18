---
layout: default
nav_order: 2
title: Objectifs du projet
---

# Objectifs du projet

{: .note-title }
>Machine Week
>
> Le but du projet est de partir d'une petite fraiseuse à commande numérique de la marque VEVOR et de la transformer en une machine qui joue au morpion avec un autre utilisateur. 


## Contexte

{: .highlight }
> Le projet est dans le cadre d'un échange entre les bachelors SNTI d'Unilasalle AMIENS, et les Bachelors AGRITEC d'Unilasalle BEAUVAIS

## Problème et public cible

{: .highlight }
> A la fin du projet le but est d'avoir une machine capable de jouer au morpion en autonomie avec une personne, avec des temps de réponse adapté et une capacité de jouer correctement.

## Cahier des charges

{: .highlight}
> La fraiseuse doit être capable de jouer au morpion en utilisant une ventouse pour attraper, déplacer et déposer des pièces en forme de croix (X) et de rond (O) dans les cases du jeu.
> 
> La machine doit placer les pièces sur une grille de 113 × 113 mm, composée de 9 cases réparties sur 3 lignes et 3 colonnes.
> Les pièces doivent être placées au centre de chaque case.
> 
> La machine doit déposer les pièces avec une précision souhaitée de ± 1 mm pour qu'elles soient correctement positionnées dans les cases.
> 
> La fraiseuse se positionne au-dessus de la pièce à récupérer.
> Elle descend et active la ventouse pour attraper la pièce.
> Elle remonte et se déplace vers la case choisie.
> Elle descend et désactive la ventouse pour déposer la pièce.
> Elle remonte et retourne en position d'attente.
> Elle attend le prochain tour avant de recommencer.
> La machine doit permettre de réaliser une partie complète de morpion en moins de 10 minutes, en comptant les déplacements et les pauses entre les joueurs.
>
> Le projet sera considéré comme réussi si :
> La ventouse arrive à attraper les pièces.
> La machine déplace les pièces sans les faire tomber.
> Les pièces sont déposées dans les bonnes cases.
> La machine respecte les positions programmées.
> Les déplacements sont réalisés automatiquement grâce au G-code.
> Une partie complète peut être réalisée en moins de 10 minutes.
>
> - Jouer au morpion avec la machine et avoir une vraie concurence.
>
> - Prendre en main la machine et son logiciel G-code et vérifier que toutes les informations qu’on lui envoi s’exécutent à la perfection.
>
> - Modéliser toutes les pièces que l’on a besoin tel qu’un porte stylo à l’aide de Fusion 360, Solidworks, OnShape.
>
> - Utiliser les machines tel que les imprimantes 3D et les découpeuses laser.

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
```