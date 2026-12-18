---
layout: default
nav_order: 7
title: Tests et résultats
---

# Tests et résultats

{: .a_supprimer }
> Cette page apporte la **preuve** que votre projet répond au cahier des charges.
> Reprenez les critères de la page **Objectifs du projet** et écrivez un protocole
> de test pour chacun, puis notez les résultats, **y compris les échecs**.
> Voir [Documenter les tests et résultats](https://doc.makerspace-amiens.fr/workshops/methodologie-de-projet/tutorials/documenter-tests-resultats/).

## Synthèse

{: .a_modifier }
> Un tableau récapitulatif des critères testés. Exemple :

| Critère | Attendu | Mesuré | Validé |
|---|---|---|---|
| Taux de tri correct | ≥ 80 % sur 20 essais | 85 % | ✅ |
| Autonomie sur batterie | ≥ 4 h | 3 h 30 | ❌ |

| N° | Fonction / Objectif | Critère à respecter | Niveau d'exigence | Validité |
|----|---------------------|---------------------|-------------------|-------------------------|
| 1 | Jouer au morpion | La fraiseuse doit pouvoir jouer une partie de morpion contre un joueur. | Partie complète et fonctionnelle | ✅ |
| 2 | Manipuler les pièces | La ventouse doit réussir à attraper les pièces X et O. | Aucune pièce ne doit tomber lors de la prise. | Tester la prise des différentes pièces. |
| 3 | Déplacer les pièces | La machine doit transporter les pièces jusqu'aux cases choisies. | Aucun décrochage pendant le déplacement. | Effectuer plusieurs déplacements avec la ventouse. |
| 4 | Respecter les dimensions | La machine doit placer les pièces sur une grille de 113 × 113 mm. | Grille de 3 lignes et 3 colonnes (9 cases). | Mesurer la grille et vérifier les coordonnées. |
| 5 | Positionner les pièces | Les pièces doivent être déposées au centre des cases. | Précision souhaitée de ± 1 mm. | Mesurer l'écart entre la pièce et le centre de la case. |
| 6 | Automatiser les déplacements | Les mouvements doivent être réalisés automatiquement avec du G-code. | Exécution correcte des commandes programmées. | Lancer un programme G-code et observer les déplacements. |
| 7 | Respecter le cycle de fonctionnement | La machine doit descendre, attraper, remonter, déplacer, déposer et revenir en attente. | Cycle complet réalisé automatiquement. | Observer et valider chaque étape du cycle. |
| 8 | Respecter le temps de jeu | Une partie complète doit être réalisée rapidement. | Moins de 10 minutes, pauses comprises. | Chronométrer une partie complète. |
| 9 | Respecter les coordonnées | La fraiseuse doit atteindre les positions programmées. | Écart maximal souhaité de ± 1 mm au dépôt. | Comparer les positions réelles aux coordonnées du G-code. |
| 10 | Assurer une concurrence au joueur | La machine doit pouvoir jouer de manière cohérente et compétitive. | Jouer des coups valides et chercher à gagner ou à bloquer l'adversaire. | Réaliser plusieurs parties contre la machine. |
| 11 | Maîtriser le logiciel | Comprendre et utiliser le logiciel de commande de la fraiseuse. | Être capable de programmer et d'exécuter les déplacements. | Réaliser des tests de commandes G-code. |
| 12 | Modéliser les pièces | Concevoir les pièces nécessaires au projet (support de ventouse, porte-stylo, etc.). | Pièces adaptées aux dimensions et aux contraintes de la machine. | Vérifier les modèles 3D sur Fusion 360, SolidWorks ou Onshape. |
| 13 | Fabriquer les pièces | Utiliser les imprimantes 3D et les découpeuses laser. | Pièces fabriquées et fonctionnelles. | Tester l'assemblage et le fonctionnement des pièces. |
| 14 | Assurer la répétabilité | La machine doit pouvoir reproduire les mêmes déplacements. | Positionnement correct lors de plusieurs essais. | Répéter plusieurs fois le même cycle. |
| 15 | Valider le projet complet | Tous les éléments doivent fonctionner ensemble. | Réaliser une partie complète sans intervention manuelle sur les déplacements des pièces. | Effectuer une démonstration finale. |



## Test : taux de tri correct

{: .a_modifier }
> Exemple de protocole : dupliquez cette section pour chaque critère testé.

**Critère visé :** ≥ 80 % sur 20 essais (voir le cahier des charges).

**Méthode :** déposer 20 déchets connus un par un, noter la catégorie détectée.

**Conditions :** éclairage de la salle d'exposition, température ambiante.

| Essai | Déchet réel | Détection | Correct ? |
|---|---|---|---|
| 1 | Plastique | Plastique | ✅ |
| 2 | Verre | Métal | ❌ |
| … | … | … | … |

**Résultat :**

$$
\tau = \frac{n_{\text{corrects}}}{n_{\text{essais}}} = \frac{17}{20} = 85\,\%
$$

Critère atteint. Les 3 erreurs concernent des bouteilles en verre teinté.

## Test : autonomie sur batterie

{: .a_modifier }
> Les formules s'écrivent en LaTeX entre `$$` : seules sur leur ligne (avec une
> ligne vide avant et après) elles sont centrées, dans une phrase elles restent
> dans le texte. Le `$` simple ne fonctionne **pas** sur le site.

Avec une batterie de capacité $$C = 2000\ \text{mAh}$$ et un courant moyen
mesuré de $$I_{\text{moy}} = 570\ \text{mA}$$, l'autonomie théorique vaut :

$$
t = \frac{C}{I_{\text{moy}}} = \frac{2000}{570} \approx 3{,}5\ \text{h}
$$

Mesurée : 3 h 30, critère non atteint (≥ 4 h). Piste : mise en veille du capteur
entre deux déchets.

{% include graphique.html csv="assets/data/decharge-batterie.csv" titre="Décharge de la batterie" y="Tension (V)" %}

{: .a_modifier }
> Le graphique est tracé à partir du fichier `docs/assets/data/decharge-batterie.csv` :
> première colonne pour l'axe X, une colonne par courbe, les noms des colonnes
> servent de légende. Exportez vos mesures en CSV (tableur, moniteur série…),
> placez le fichier dans `docs/assets/data/` et changez le nom dans l'include.
> Options : `type="bar"` pour un histogramme, `type="scatter"` pour des points seuls.
