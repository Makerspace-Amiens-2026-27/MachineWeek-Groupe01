---
layout: default
title: G-code
parent: Conception
has_children: True
nav_order: 3

---

# GCODE

{: .highlight}
> La machine lie du Gcode donc pour tout les déplacement donc nous utiliserons ce langage pour communiqué avec elle.

## Création de GCODE a la main

{: .highlight }
> Pour prendre en mains le Gcode nous avons ecrit a la mains du Gcode. 
> 
> Pour cela, nous avons opté pour un petit carré avec une croix au milieu.
>  
> Cela nous a permis de comprendre comment fonctionne les coordonnés X, Y et Z.
 
``` bash
G1 X0 Y0 F1000
G1 X150
G1 Y-150
G1 X0
G1 Y0
G1 X75 Y-75
G1 X0 Y-150
G1 X150
G1 X75 Y-75
G1 X150 Y0
```

## Dessin du logo avec ChatGPT

{: .highlight }
> Pour dessinné le logo nous avons envoyer un prompt a Chat GPT et il nous a donc fournie le GCODE.

``` bash
Bonjour, peut tu me convertir cet image en gcode, sachant quel doit faire 15 cm par 15 cm. 
Ce Gcode doit fonctionner sur une VEVOR 3018
```

{: .highlight}
> Une fois le Gcode recupérer nous avons effectuer le Zero comme il le demandais.
> Puis nous avons lancé le dessin

<video src="assets/video/Makerspace2.mp4" title="test le Projet" style="width: 100%;"></video>

## Environnement


{: .a_modifier }
> Langage, bibliothèques, comment installer et lancer l'application.

[📁 Code du software]({{ site.gh_edit_repository }}/tree/main/project/software){: .btn }
