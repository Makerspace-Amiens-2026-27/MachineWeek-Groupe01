---
layout: default
title: G-code
parent: Conception
has_children: True
nav_order: 3

---

# G-CODE

{: .highlight}
> La machine lit du G-code donc pour tous les déplacements donc nous utiliserons ce langage pour communiquer avec elle.

## Création de G-CODE à la main

{: .highlight }
> - Pour prendre en main le G-code, nous avons écrit à la mainé du G-code.  
> - Pour cela, nous avons opté pour un petit carré avec une croix au milieu.
> - Cela nous a permis de comprendre comment fonctionne les coordonnés X, Y et Z.
 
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
> Pour dessiner le logo, nous avons envoyé un prompt à Chat GPT et il nous a donc fournit le G-CODE.

``` bash
Bonjour, peux tu me convertir cette image en g-code, sachant qu'elle doit faire 15cm par 15cm. 
Ce G-code doit fonctionner sur une VEVOR 3018
```

{: .highlight}
> Une fois le G-code recupéré, nous avons effectué le Zéro comme il le demandait.
>
> Puis nous avons lancé le dessin.

<video src="assets/video/Makerspace2.mp4" title="test le Projet" style="width: 100%;"></video>

## Environnement


{: .a_modifier }
> Langage, bibliothèques, comment installer et lancer l'application.

[📁 Code du software]({{ site.gh_edit_repository }}/tree/main/project/software){: .btn }
