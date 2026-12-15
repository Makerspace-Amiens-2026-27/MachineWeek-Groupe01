---
layout: default
nav_order: 4
title: Études et choix techniques
---

# Études et choix techniques


<!-- (ajoutez `has_children: true` ici et `parent: Études et choix techniques` dans les sous-pages). -->

## Recherche de l'existant

{: .a_modifier }
> Projets du MakerSpace des années précédentes, projets en ligne (Hackaday,
> Instructables, GitHub…), produits du commerce : qu'est-ce qui fait déjà quelque
> chose de proche, et qu'est-ce que vous en retenez ? Citez vos sources.
> Voir [Rechercher l'existant et étudier la faisabilité](https://doc.makerspace-amiens.fr/workshops/methodologie-de-projet/concepts/rechercher-existant-faisabilite/).

| Solution étudiée | Source | Avantages | Inconvénients | Ce qu'on retient |
|---|---|---|---|---|
| Capteur de couleur TCS3200 | Projet Hackaday similaire | Simple, bien documenté | Sensible à la luminosité ambiante | À tester sous l'éclairage réel |
| Tri par poids (balance) | Produit du commerce | Fiable, peu de composants | Ne distingue pas verre et plastique de même poids | Écarté : ne répond pas au besoin |
| Vision par caméra | Forum robotique | Précis, flexible | Complexe à mettre en œuvre dans le délai | Écarté pour ce projet, piste pour une v2 |

## Choix techniques-

{: .highlight }
> Nous avons choisi la fraiseuse a commande numérique de la marque VEVOR car elle a un cout réduit et parce qu'elle nous a été fournis par le Makerspaces
 
La machine ce déplace sur 3 axe différent :
 - Axe X : déplacement Horizontal
 - Axe Y : déplacement Axial
 - Axe Z : déplacement Vertical

Sur la machine le mouvement est transmis par un moteur qui met en rotation un axe fileté pour ensuite transmettre le mouvement mécanique aux différents objets (foret, perceuse, et la table…)
- La course en Z par rapport au foret est de 40mm.
- La course en X est de 300mm.
- La course en Y est de 180mm.
1 seule anomalie est présente sur notre machine, c’est l’absence de protège fil, sinon absence de jeu, de vis desserrer, de manque d’une pièce, ou encore d’un patinage.

## Etude de l'usage de la machine

{: .note-title }
> Pour commencer
>
> Nous avons relevez la version du Firmware en place sur la machine via le logiciel UGS, afin de communiquer avec la machine depuis un ordinateur

Nous avons utilisé la commande : 
``` bash
$I
```
Et nous avons optenu :
``` bash
[VER: 1.1f.20170801:]
[OPT:V,15,128]
ok
```

{: .highlight }
> Ensuite pour comprendre le foncrionnement de la machine nous avons récupérer la liste complète des réglages de machines :

Avec la commande suivante :
``` bash
$$
```
Resultat :
``` bash
$0 = 10    (Step pulse time, microseconds)
$1 = 25    (Step idle delay, milliseconds)
$2 = 0    (Step pulse invert, mask)
$3 = 2    (Step direction invert, mask)
$4 = 0    (Invert step enable pin, boolean)
$5 = 0    (Invert limit pins, boolean)
$6 = 0    (Invert probe pin, boolean)
$10 = 1    (Status report options, mask)
$11 = 0.010    (Junction deviation, millimeters)
$12 = 0.002    (Arc tolerance, millimeters)
$13 = 0    (Report in inches, boolean)
$20 = 0    (Soft limits enable, boolean)
$21 = 0    (Hard limits enable, boolean)
$22 = 0    (Homing cycle enable, boolean)
$23 = 0    (Homing direction invert, mask)
$24 = 25.000    (Homing locate feed rate, mm/min)
$25 = 500.000    (Homing search seek rate, mm/min)
$26 = 250    (Homing switch debounce delay, milliseconds)
$27 = 1.000    (Homing switch pull-off distance, millimeters)
$30 = 1000    (Maximum spindle speed, RPM)
$31 = 0    (Minimum spindle speed, RPM)
$32 = 0    (Laser-mode enable, boolean)
$100 = 800.000    (X-axis travel resolution, step/mm)
$101 = 800.000    (Y-axis travel resolution, step/mm)
$102 = 800.000    (Z-axis travel resolution, step/mm)
$110 = 1000.000    (X-axis maximum rate, mm/min)
$111 = 1000.000    (Y-axis maximum rate, mm/min)
$112 = 600.000    (Z-axis maximum rate, mm/min)
$120 = 30.000    (X-axis acceleration, mm/sec^2)
$121 = 30.000    (Y-axis acceleration, mm/sec^2)
$122 = 30.000    (Z-axis acceleration, mm/sec^2)
$130 = 200.000    (X-axis maximum travel, millimeters)
$131 = 200.000    (Y-axis maximum travel, millimeters)
$132 = 200.000    (Z-axis maximum travel, millimeters)
ok
```

{: .highlight }
> Dans cette liste, différents réglages de la machine sont possibles mais nous avons identifié les plus importants :

-	$100 = 800.000 : Le moteur de l'axe X reçoit 800 impulsions pour avancer de 1 mm.
-	$101 = 800.000 : Le moteur de l'axe Y reçoit 800 impulsions pour avancer de 1 mm.
-	$102 = 800.000 : Le moteur de l'axe Z reçoit 800 impulsions pour avancer de 1 mm.
-	$110 = 1000.000 : L'axe X peut se déplacer jusqu'à 1 000 mm/min (soit environ 16,6 mm/s).
-	$111 = 1000.000 : L'axe Y peut se déplacer jusqu'à 1 000 mm/min (soit environ 16,6 mm/s).
-	$112 = 600.000 : L'axe Z est plus lent et plafonne à 600 mm/min (soit 10 mm/s).
-	$120 = 30.000 : L'axe X accélère à 30 $\text{mm/s}^2$.
-	$121 = 30.000 : L'axe Y accélère à 30 $\text{mm/s}^2$.
-	$122 = 30.000 : L'axe Z accélère à 30 $\text{mm/s}^2$.
-	$130 = 200.000 : L'axe X peut parcourir au maximum 200 mm.
-	$131 = 200.000 : L'axe Y peut parcourir au maximum 200 mm.
-	$132 = 200.000 : L'axe Z peut parcourir au maximum 200 mm.

### Bilan

{: .highlight }
> Après s’être rassembler avec notre équipe pour expliquer ce que chacun a fait, nous avons fait un rapport de ce qui fonctionne. Nous avons donc une machine qui fonctionne correctement sans jeu, sans patinage… 
> 
> La fraiseuse se déplace correctement sur ses 2 axes (X et Z), ainsi que la plateforme sur son axe Y. Les moteurs fonctionnent également correctement.
>  
> Ayant compris et analyser le fonctionnement de la machine, nous avons pu régler comme il faut notre machine.
>  
> Et enfin, nous avons remarqué un manque de protection des fils électriques de notre machines. 
