---
layout: default
title: Mise en marche de la machine
parent: Études et choix techniques
nav_order: 2
---

# Mise en marche de la machine

{: .highlight}
> Pour cela nous avons vérifié que chaque axe parcourt correctement la distance donnée sur UGS. 

## Test de l'axe X

Nous avons alors envoyé la requête ci-dessous :
``` bash
G91
G1 X20 F500
G90
```

{: .highlight}
> - G91 : Passe la machine en coordonnées relatives (les déplacements se font par rapport à la position actuelle de la fraise, et non par rapport à l'origine de la pièce).
>
> -	G1 X20 F500 : Déplace l'axe X de 20 mm (vers la droite si le sens de câblage standard est respecté) à une vitesse d'avancement (F) de 500 mm/min.
> 
> - G90 : Remet la machine en coordonnées absolues (bonne habitude pour éviter que les programmes suivants se comportent bizarrement).




{: .highlight}
> Nous pouvons voir que la machine parcourt exactement la bonne distance.*
> 
> ![Poster du projet](assets/images/Image1.jpg)

## Test de l'axe Y

{: .highlight}
> Nous avons effectué la même opération pour l’axe Y :

Nous avons alors envoyé la requête ci-dessous  :
``` bash
G91
G1 Y20 F500
G90
```

{: .highlight}
> Ce qui nous a donné encore une fois la bonne distance, malgré une très légère marge d’erreur qui est dû au trait du stylo qui n’est pas parfait sur la photo :
> 
> ![Poster du projet](assets/images/Image2.jpg)

## Test de l'axe Z

{: .highlight}
> Nous avons effectué la même opération pour l’axe Z :

Nous avons alors envoyé la requête ci-dessous  :
``` bash
G91
G1 Z20 F500
G90
```

{: .highlight}
> Ce qui nous a donné une bonne valeur en prenant la marge d’erreur d’un mètre, qui seul lui passait entre la fraise et la plaque :
> 
> ![Poster du projet](assets/images/Image3.jpg)