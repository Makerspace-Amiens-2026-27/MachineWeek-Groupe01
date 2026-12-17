---
layout: default
title: Fraiser de la mousse
parent: G-code
nav_order: 2
---

# Fraiser dans la mousse

{: .note-title}
> Pour commencer :
>
> - Nous avons décidé de graver une demi-sphère. 
> - Nous avons tout d’abord mesurer le diamètre de la fraise (3mm) et la longueur de sa partie coupante (15mm). 
> - La fraise fait 20mm de longueur.

Ensuite, dans un bout de mousse, nous avons découpé un petit cube de 2cm par 2cm par 2cm que nous avons collé sur une petite planche en bois avec du double face.

![Carré de moussse collé](assets/images/Mousse-colle.jpg)

{: .highlight}
> Ensuite sur Fusion, nous avons modélisé un petit dôme en partant d’une sphère de 10mm que nous avons extrudé à la moitié comme ci-dessous. 

{% include model3d.html src="/conception/assets/models/dome.glb" alt="Demi Sphère" %}

[Notre pièce sur Fusion 360](https://a360.co/4BAnTDo){: .btn .fs-5 .mb-4 .mb-md-0 }

{: .highlight}
> Nous avons par la suite exporté ce fichier au format .stl dans kiri : moto. 
> 
> Ensuite nous avons enregistré le format de la fraise comme ci-dessous :
> ![Image réglage 1](assets/images/rlg1.png)
> 
> Ensuite nous avons ajouté la taille du bloc de mousse (brut) puis ajouter les différentes opérations que la fraise allait effectuer 
> 
> ![Image réglage 2](assets/images/rlg2.png)
>
> Rough correspond à l’ébauche, le retrait de matière le plus gros donc le dégrossissement de la mousse.
>  
> Ensuite nous avons ajouté une opération de contour qui permet d’effectuer les finitions lisse autour du dôme. Sur la photo il y en a deux car, l'un parcours l’axe X et l’autre Y.
> 
> Enfin un out line pour découper le contour extérieur.
> 
> Nous avons opté pour une vitesse de 400 tr/min à la fraise pour découper de la mousse, cela est largement suffisant et ne dépasse pas la vitesse max $30 de la machine qui est de 1000 tr/min.

![Image onshapes](assets/images/Onshp1.png)

{: .highlight}
> La case « prévisualiser » nous a permis d’avoir un aperçu des différentes passes que la fraise effectuera afin de créer le dôme.
>
> Kiri : moto à transformé mes différentes passes de fraiseuse en langage G-CODE que voici ci-dessous : [G-code de la shpère]({{ site.gh_edit_repository }}/tree/main/project/firmware),

{: .highlight}
> A la suite de cela nous nous sommes rendus sur le site NC Viewer afin d’y insérer le programme G-CODE où nous avons eu accès à différents éléments :
> -	l’en-tête : unités, mode de coordonnées ; 
> -	la mise en marche de la broche, et sa vitesse ; 
> -	le premier passage dans la matière : à quelle profondeur, à quelle vitesse ; 
> -	la fin : remontée de l’outil, arrêt de la broche.

![Nc viewer](assets/images/NCvw.jpg)

{: .highlight}
> Enfin, direction UGS afin de définir le point 0 de la machine en fonction de là où la fraise va commencer à graver, essais à vide sans la mousse puis lancement de la gravure. Ce qui nous à donner ce résultat : 
> 
> ![Photo fini](assets/images/finish.jpg)
