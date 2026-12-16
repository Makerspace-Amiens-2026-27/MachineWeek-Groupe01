---
layout: default
title: Support a stylo
parent: Mécanique
grand_parent: Conception
nav_order: 1
---

# Support a stylo en 3D 

{% include model3d.html src="assets\models\support-stylo-5.glb" alt="Support a stylo" %}



## Conception du support

{: .highlight }
> Sur la photo si dessus nous avons fait un cylindre de 45 MM pour pouvoir le mettre directement sur le porte outils de la machine VEVOR.
> Pour mettre le stylo le trou et de 12 MM ce qui et la dimension de notre stylo l'épaisseur de la pièce fait 6 MM.
> 

![image solidworks 1](assets/images/sldw1.png)

{: .note-title }
> Difictulté 1 :
> 
> La première difficulté rencontrée a été que le stylo tenait très mal dans le porte stylo car il y avait que 1.5 cm qui tenais le stylo, l'insert en laiton avait que 3 mm pour tenir aux lieux de 6 MM.
> Ce qui influençait sur l'écriture avec le VEVOR car le stylo bougé.
> Une difficulté a été la solidité de l'ensemble car chaque rond était tenu que par 3 millimètres d'épaisseur.
> Vous pouvez le visualisé si dessous

![image solidworks 2](assets/images/sldw2.png)
![image solidworks 3](assets/images/sldw3.png)
![image solidworks 4](assets/images/sldw4.png)
![image solidworks 5](assets/images/sldw5.png)


{: .note-title }
> Difficulté 2 :
> 
> Après avoir fini l’impression de notre premier porte-feutre, nous avons rencontré un problème. L’épaisseur de notre pièce n’était pas suffisante, alors nous n’avons pas pu mettre en place l’insert dans celle-ci.
> Visulaisez si dessous

![image support 1](assets/images/Image7.jpg)

{: .note-title}
> Nouvelle modélisation :
> 
> Pour répondre à nos deux problématique (la solidité, et l’épaisseur), nous avons décidé de refaire notre modélisation afin d’y apporter quelques modifications.
> Il garde les mêmes dimensions que le précédent.

![image solidworks 6](assets/images/sldw6.png)

{: .highlight}
> A la fin nous optenons cela :


<img src="assets/images/Image9.jpg" title="Image pièce final 1" style="width: 45%">
<img src="assets/images/Image10.jpg" title="Image pièce final 2" style="width: 45%">


## Fabrication

Procédé, réglages, temps de fabrication. Les fichiers sont dans le repo :
[impression 3D]({{ site.gh_edit_repository }}/tree/main/project/mcad/3d-print),
[découpe laser]({{ site.gh_edit_repository }}/tree/main/project/mcad/laser-cutting).
