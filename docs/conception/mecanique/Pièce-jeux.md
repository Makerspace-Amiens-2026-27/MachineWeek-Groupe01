---
layout: default
title: Création de pièce de jeux
parent: Mécanique
grand_parent: Conception
nav_order: 3
---
# Modélisation des pièces pour jouer au morpion

{: .note-title}
> Essai 1 :
>
> Contrainte pour les pièces => il faut une surface lisse de 20mm pour que la ventouse fonctionne correctement (sinon la ventouse va mal aspirer puisqu’il y aura de l’air), le cercle fonctionne mais la croix ne fonctionne pas donc nous avons fait un carré avec 4 oreilles pour rappeler une croix .


{: .highlight_y-title }
> Cercle :
>
> - Dimension cercle ext => 50mm
> - Dimension cercle milieu => 25mm
> - Dimension cercle int => 22mm
> - Procédé=> cercle exterieur en premier, puis extrusion de 1mm, puis traçage des deux autres cercles en sélectionnant le grand cercle comme plan, faire une projection de la pièce puis enregistrer cette projection en sélectionnant l’esquisse qui comprend la projection et enfin exporter au format .dxf, pour finir par découper et graver.
> 
> ![Rond 1 sur Fusion](assets/images/fc1.png)
> ![Rond 1 1ère essai](assets/images/rd1.jpg)

{: .note-title}
> Carré croix
>
> - Dimension carré => 25mm de coté;
> - Dimension oreilles (rectangle) => largeur: 5mm longueur: 38mm x2 centré sur les 4 croix du carré;
> - Procédé => carré, puis les deux rectangles, puis combiner pour n’avoir qu’un seul corps, faire une projection de la pièce puis enregistrer cette projection en sélectionnant l’esquisse qui comprend la projection et enfin exporter au format .dxf, pour finir par découper et graver.
> 
> ![Carré croix 1 sur Fusion](assets/images/fc2.png)
> ![Carré croix 1 1 ère essai](assets/images/cc1.jpg)

{: .highlight_y-title}
> - Le problème du 1er essai
> - Problème du carré croix => la croix fait beaucoup plus petite que le cercle
> - Problème => cercle trop grand pour pouvoir faire un morpion complet sur le plateau de la machine.

![Photo Rond et carré croix](assets/images/rd&cc.jpg)

{: .note-title}
> Essai 2 :
>
> Contrainte pour les pièces => il faut une surface lisse de 20mm pour que la ventouse fonctionne correctement le cercle fonctionne mais la croix ne fonctionne pas donc 2 carrés pour faire une étoile plus jolie visuellement que le design précédent. Faire des pièces moins grandes. Garder le même design entre les deux pièces.

{: .highlight_y-title}
> Cercle
>
> - Dimension cercle ext => 30mm
> - Dimension cercle int => 27mm
> - Procédé => cercle exterieur, puis cercle interieur sur le même plan, extrusion de 1mm, faire une projection de la pièce puis enregistrer cette projection en sélectionnant l’esquisse qui comprend la projection et enfin exporter au format .dxf, pour finir par découper et graver.
>
> ![Rond sur fusion](assets/images/fc3.png) 
> ![Photo du résultat](assets/images/rd2.jpg)


{: .note-title}
> Carré croix
>
> - Dimension des 2 grands carrés=> 22mm 
> - Dimension petit carré => 16.5mm
> - Procéder => sélectionner un plan et faire les 2 grands carrés et le petit, placer les 2 grands carrés  pour former une etoile et scinder les deux ensembles puis rajouter le petit carré en le centrant extrusion 1mm, faire une projection de la pièce puis enregistrer cette projection en sélectionnant l’esquisse qui comprend la projection et enfin exporter au format .dxf, pour finir par découper et graver.
>
> ![Carré croix sur fusion](assets/images/fc4.png)
> ![Photo résultat](assets/images/cc2.jpg)

{: .highlight_y-title}
> Résultat final
>
> Cela rend comme souhaité donc nous gardons ses modèles.

![Photo Rond et carré croix](assets/images/rd&cc2.jpg)

### Fabrication

Procédé découpe laser :
[Découpe Laser]({{ site.gh_edit_repository }}/tree/main/project/mcad/laser-cutting)




