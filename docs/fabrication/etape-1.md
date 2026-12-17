---
layout: default
title: "Étape 1 : Création du jeux"
parent: Code du jeux
nav_order: 1
---

# Étape 1 : Création du code avec claude

## Prompt 1

{: .note-title}
> Pour commencer
>
> Pour jouer au morpion nous avons demander a claude de creer un script python

Nous avons envoyer ce prompt :
``` bash
J'ai besoin de faire un code python qui doit permettre de jouer au morpion,

Il doit envoyer les commande en G code sur le logiciel UGS automatiquement, il doit permettre une entré User d’un coté et de l’autre un système autonome qui joue comme un robot.

Nous utilisons comme base une fraiseuse vevor 3018 ou nous remplacer la fraise par une petite pompe avec une ventouse, donc tu doit intégrer cela au code pour que le G code le sorte automatiquement de plus laisse nous une parti a compléter ou l’on va rentré les position des différentes case pour le socle de jeux
```

Voici ça reponse : 
Je vérifie d'abord comment UGS accepte les commandes externes, pui j'écris le script.


J'ai écrit morpion_cnc.py, un fichier unique Python. Je l'ai sans machine : en mode simulation, et avec un faux serveur qui imite UGS. Il n'a pas encore tournée sur votre vraie 3018 ni avec le vrai UGS. Le premier essai sur la machine repose-repos à faire.

{: .note-title}
> Ce que fait le programme :
> 
> Le joueur human tape le numéro d'une case (1 à 9) au clavier.
> 
> Le robot son coup avec un algorithme qui calcule tous les coups possibles. Il y a niveaux trois : facile, moyen et difficile. En difficile, j'ai essay toutes les moins de jouer contre lui (16 752 par-ties) et il n'en a perdu.
> 
> Versez le coup d'État, le programme écrit le G-code et l'envoi seul tout à la machine. 
> 
> La ven-touse : descend sur une pièce de la réserve et la pompe (M3 S1000) ; assister à que le vide se faise, puis reves ; va au-dessus de la case et descendre; coupé la pompe (M5), assister à la pièce se se décolleté, pui.
> 
> À la fin de la partie, il propose de remettre chaque pièce à sa place dans la réserve.
> 
> L'envoi vers UGS (mode par défaut)
> 
> Le script pass par le Pendentif web d'UGS, une petite interface web intégrée à UGS. Il faut l'acti-ver dans UGS (port 8080 par défaut) garder et la fraiseuse dans UGS.
> 
> 
> Le script les transferts commandes à l'adresse /api/v1/machine/sendGcode. UGS découpe le texte ligne reçu par ligne et transmet chaque ligne à la machine. raw.githubusercontent.com
>  
> Avant le coup suivant, il assist que la machine ait fini. Pour cela, il interroge /api/v1/sta-tus/getStatus, pas la réponse un champ de conte state qui donne l'état de la machine, jusqu'à lire « IDLE » (au repos). raw.githubusercontent.com
>
>
> Si ça pose problème, il y a trois autres modes: serie(envoi direct par USB, UGS des êtres end-connecté), fichier(un fichier .nc par coup, à lancer vous-même dans UGS) et simulation(affiche juste le G-code).
>

{: .highlight_y-title}
> La partie à compléter :
> 
> En haut du fichier, une section bien encadrée contient :
> - CASES : la position X, Y des 9 cas;
> - RESERVE_HUMAIN Et RESERVE_ROBOT : 5 emplacements ;
> - moins de hauteur Z_SECURITE, Z_RESERVEEt Z_CASE;
> - la position de rangement de la tête.
> - Les valeurs présentes déjà des exemples. 
> - Le programme refuse de faire la machine à mixer tant que vous n'avez pas mis POSITIONS_VALIDEES = True.
>
>
> Ordre conseillé pour astronome
>
>
> Les positions en prise les coordonnées « Work » affichées dans UGS.
>
> Lancez --test-pompe pour vérifier la pompe.
>
> Lancez --calibrer : la ventouse s'arrête au-dessus de cas et de chaque réserve de salle de séjour de chaque pour que vous vérifiéez.
>
> Passeau POSITIONS_VALIDEES = True, puis.
>
>
> Trois réglages à vérifier sur la 3018
>
>
> Le branchement : la pompe être être branchée sur la sortie du moteur broche.
>
> Le mode laser : dans les réglages du contrôleur, il faut $32=0. Sinon, la pompe ne s' que allumet pendentif les déplacements.
>
> La : Avec $30=1000, la commande S1000 donner la pleine puissance.
>
>
> Pour arrêter la machine, Ctrl+C envoyé un arrêt d'urgence (réinitialisation douce), coupe aussi la pompe. Gardez quand même le bouton Stop d'UGS à de main portée les premiers essais.


Il nous a donnée ce code a compléter :
- [morpionV1]({{ site.gh_edit_repository }}/tree/main/project/firmware/)

## Prompt 2

{: .highlight}
> Après cela nous nous somme rendu compte qu'avoir une interface pour piloté la machine et réglé celle ci serais utile.
> Donc nous avons demander a Claude de rajouter une interface graphique et une interface de Debug pour réglé les position des pièce ainsi que les position possibl pour jouer.
> Voici donc le prompte qu'on lui a envoyer : 

```bash
Peux-tu nous ajouter une interface graphique et un menu debug
```

Je va adapter une interface graphique Tkinter (fournie avec Python, rien à installer) dans un fichier second, avec un Debug. Je dois d'abord adaptateur un peu le moteur pour que l'interface pure s'y brancher.

J'ai une interface graphique avec panneau avec Un Debug, dans un nouveau fichier morpion_cnc_gui.py. Elle utilise Tkinter, qui est fourni avec Python : il n'y a rien à installer en plus. Je l'aiee test en simulation en mode (avec un écran virtuel et des captures), pas encore avec UGS ni sur la 3018.

Fichiers

Mises morpion_cnc_gui.py dans le même dossier que morpion_cnc.py, puis lancez python morpion_cnc_gui.py.
J'aia modificateur dû morpion_cnc.py pour que l'interface peut le piloter : utilisez la nouvelle version.
La partie où vous entrez les positions des cases n'a pas bougé. Le mode ligne de commandement marche toujours.

Fenêtre principale (capture 1_principal_c.png)

Plateau : sur jouer en sur une case ou avec les touches 1 à 9.
Connexion : choix du mode (UGS série,, fiche ou simulation), pui Connecter. Elle affiche l'état de la machine, sa position et l'état de la pompe.
Partie : qui commence, niveau du robot, et une option « la machine pose isus pièces ». Il y a aussi les boutons Nouvelle partie, Reprendre (après erreur) et Ranger le plateau.
Arrêt d'urgence : un gros bouton rouge, ou la touche Échap. Il arrête les axes et coupé la pompe ; le bouton « Réarmer » permis desuite.
Journal : il garde la trace de tout ce qui se passe, et peut sur l'enregistrement.
Sécurité : tant que les positions ne est pas valide, un bandeau orange s'afficher sur ne peut pas jouer sur la machine vraie.

Menu Débogage (Ctrl+D)

Machine :
État et position X / Y / Z ;
Pompe ON, Pompe OFF, test de 2 s ;
déplace les manuels par boutons ou flèches et PageUp / PageDown, avec un pas de réglable 0,1 à 50 mm ;
déverrouillage ($X) et réinitialisation douce.
Positions / calibration :
liste de toutes les cas et réserves;
boutons « aller au-dessus » et « descendre près de la pièce », et une visite suivante qui passe d'une position à la ;
« la position actuelle ici » : vous amenez la ventouse avec les déplacements manuels, puiz vous, et la position position este recopier sans rien ;
test de prise et dépose, et des dimensions de la hauteur Z;
« dans morpion_cnc.py » : écrit les valeurs dans le fichier et fait d'abord une copie .bak.
Réglages : vitesses, temps d'attente de la pompe, commande pompe. Une option Pas à pas perm de voir et confirmer chaque bloc de G-code avant sonenvoi.
Console G-code : taper un commande à la main ou envoyer un fichier .nc. Les réponses de la machine ne s'affichent qu'en mode série. En mode UGS, elles dans la console d'UGS.
IA / jeu : analyse de chaque cas, suggestion de coup, scores affichés sur le plateau. Il y a aussi un mode démo robot contre robot, qui peut tourner en boucle pour tester la machine sur la durée.
Dernier G-code : voir, retour ou exportateur le dernier bloc envoyé.

Si une erreur arrive pendentif un coup (pièce lâchée, arrêt d'urgence...), le coup n'est pas. Le programme vous demande de vérifier le vrai plateau avant de sur « Reprendre ». Si une pièce de manque, il faut la remise à la main.

Pour votre premier premier avec essai UGS, je vous conseille de cocher « Pas à pas » dans le menu Debug : vous chaque bloc de G-code avant qu'il parte vers la machine.


Et il nous a donc rendu deux fichiers : 
- [morpion_cnc_gui.py]({{ site.gh_edit_repository }}/tree/main/project/firmware/)
- [morpion_cnc.py]({{ site.gh_edit_repository }}/tree/main/project/firmware/)

{: .highlight}
> Avec ce resultat nous avons optenue cette interface :

![mropion UI](assets/Images/morpiongui.png)

