---
layout: default
title: "Étape 1 : préparation des pièces"
parent: Code du jeux
nav_order: 1
---

# Étape 1 : Création du code avec claude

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

{: .highlight}
> Il nous a réponde que nous ne pouvions pas injecter du G-code dans UGS donc il nous a proposé d'injecter automatiquement le G-code a la carte éléctronique

Voici ça reponse : 
Une remarque avant le code : UGS ne peut pas recevoir de commandes d'un autre programme de façon simple. Il n'existe pas d'API stable pour le piloter depuis Python. La solution la plus fiable est que le script Python envoie le G-code directement à la carte GRBL de la 3018 par le port série, comme le fait UGS. UGS reste utile pour régler la machine, faire le homing et relever les positions des cases. Il faut simplement le déconnecter pendant que le script tourne, car un port série ne peut être ouvert que par un seul logiciel à la fois. Le script propose aussi un mode « fichier » : il enregistre chaque coup dans un .nc que vous ouvrez ensuite dans UGS.

Branchement de la pompe

Sur la carte de la 3018, le plus simple est d'utiliser la sortie broche (spindle) pour commander la pompe, avec un relais ou un MOSFET si la pompe le demande :

· M3 S1000 : pompe allumée (aspiration)

· M5 : pompe éteinte (la pièce est relâchée)

Si vous avez câblé la pompe sur la sortie arrosage, remplacez par M8 et M9 dans la configuration. Si la pièce ne se décroche pas bien, il faudra peut-être ajouter une électrovanne pour casser le vide.





Il nous a donnée ce code a compléter :
```python
"""
Morpion robotisé - VEVOR 3018 (GRBL) + pompe à vide / ventouse
- Le joueur humain saisit son coup au clavier (cases 1 à 9)
- Le robot joue avec l'algorithme minimax (imbattable)
- La machine prend chaque pion dans une réserve et le pose sur la case

Modes :
- "serial" : envoi direct à GRBL
- "fichier" : génère des fichiers .nc pour UGS
"""

import time
import serial  # pip install pyserial


# =====================================================================
# ================== PARTIE À COMPLÉTER ==============================
# =====================================================================

MODE = "serial"  # "serial" ou "fichier"
PORT_SERIE = "COM3"  # Windows : "COM3" | Linux : "/dev/ttyUSB0"
BAUDRATE = 115200

# Positions (en mm, coordonnées machine/travail relevées dans UGS)
# Numérotation des cases :
# 1 | 2 | 3
# 4 | 5 | 6
# 7 | 8 | 9
POSITIONS_CASES = {
    1: (0.0, 0.0),  # (X, Y) <-- À REMPLIR
    2: (0.0, 0.0),
    3: (0.0, 0.0),
    4: (0.0, 0.0),
    5: (0.0, 0.0),
    6: (0.0, 0.0),
    7: (0.0, 0.0),
    8: (0.0, 0.0),
    9: (0.0, 0.0),
}

# Réserve de pions : une position par pion (5 max par joueur)
RESERVE_HUMAIN = [  # pions du joueur (ex : X) <-- À REMPLIR
    (0.0, 0.0),
    (0.0, 0.0),
    (0.0, 0.0),
    (0.0, 0.0),
    (0.0, 0.0),
]

RESERVE_ROBOT = [  # pions du robot (ex : O) <-- À REMPLIR
    (0.0, 0.0),
    (0.0, 0.0),
    (0.0, 0.0),
    (0.0, 0.0),
    (0.0, 0.0),
]

# Hauteurs Z (sur la 3018, Z positif = vers le haut)
Z_SECURITE = 10.0  # hauteur de déplacement
Z_PRISE = 0.0      # hauteur où la ventouse touche le pion en réserve
Z_DEPOSE = 0.5     # hauteur de dépose sur le plateau

POSITION_REPOS = (0.0, 0.0)  # position où la tête se range entre les coups

# Vitesses (mm/min)
VITESSE_XY = 1500
VITESSE_Z = 500

# Commandes de la pompe
POMPE_ON = "M3 S1000"   # ou "M8" si câblée sur l'arrosage
POMPE_OFF = "M5"        # ou "M9"
TEMPO_ASPIRATION = 0.8  # secondes d'attente pour faire le vide
TEMPO_RELACHE = 0.8     # secondes d'attente pour relâcher

HUMAIN_POSE_SEUL = False  # True = le joueur pose son pion à la main


# =====================================================================
# ================== GÉNÉRATION DU G-CODE =============================
# =====================================================================

def gcode_init():
    return ["G21", "G90", POMPE_OFF, f"G0 Z{Z_SECURITE:.2f}"]


def gcode_prendre_poser(depart, arrivee):
    """Prend un pion à depart (X, Y) et le pose à arrivee (X, Y)."""
    xd, yd = depart
    xa, ya = arrivee

    return [
        f"G0 Z{Z_SECURITE:.2f}",
        f"G0 X{xd:.2f} Y{yd:.2f}",
        f"G1 Z{Z_PRISE:.2f} F{VITESSE_Z}",
        POMPE_ON,
        f"G4 P{TEMPO_ASPIRATION}",
        f"G1 Z{Z_SECURITE:.2f} F{VITESSE_Z}",
        f"G1 X{xa:.2f} Y{ya:.2f} F{VITESSE_XY}",
        f"G1 Z{Z_DEPOSE:.2f} F{VITESSE_Z}",
        POMPE_OFF,
        f"G4 P{TEMPO_RELACHE}",
        f"G1 Z{Z_SECURITE:.2f} F{VITESSE_Z}",
        f"G0 X{POSITION_REPOS[0]:.2f} Y{POSITION_REPOS[1]:.2f}",
    ]


# =====================================================================
# ================== COMMUNICATION MACHINE ============================
# =====================================================================

class Machine:
    def __init__(self):
        self.ser = None
        self.compteur_fichier = 0

        if MODE == "serial":
            self.ser = serial.Serial(PORT_SERIE, BAUDRATE, timeout=1)
            time.sleep(2)  # GRBL redémarre à l'ouverture
            self.ser.write(b"\r\n\r\n")
            time.sleep(1)
            self.ser.reset_input_buffer()
            print("Connecté à GRBL sur", PORT_SERIE)

    def envoyer(self, lignes):
        if MODE == "fichier":
            self.compteur_fichier += 1
            nom = f"coup_{self.compteur_fichier:02d}.nc"

            with open(nom, "w") as f:
                f.write("\n".join(gcode_init() + lignes) + "\n")

            print(
                f"G-code enregistré : {nom} "
                "-> ouvrez-le et lancez-le dans UGS"
            )
            input("Appuyez sur Entrée quand le mouvement est terminé...")
            return

        for ligne in lignes:
            self.ser.write((ligne + "\n").encode())

            while True:
                # Attend la réponse "ok" de GRBL
                rep = self.ser.readline().decode(errors="ignore").strip()

                if rep == "ok":
                    break

                if rep.startswith("error") or rep.startswith("ALARM"):
                    raise RuntimeError(
                        f"GRBL : {rep} sur la ligne '{ligne}'"
                    )

        self.attendre_fin()

    def attendre_fin(self):
        """Attend que la machine soit à l'arrêt (état Idle)."""
        while True:
            self.ser.write(b"?")
            rep = self.ser.readline().decode(errors="ignore")

            if "Idle" in rep:
                return

            time.sleep(0.2)

    def fermer(self):
        if self.ser:
            self.ser.write((POMPE_OFF + "\n").encode())
            self.ser.close()


# =====================================================================
# ================== LOGIQUE DU JEU ===================================
# =====================================================================

LIGNES_GAGNANTES = [
    (1, 2, 3),
    (4, 5, 6),
    (7, 8, 9),
    (1, 4, 7),
    (2, 5, 8),
    (3, 6, 9),
    (1, 5, 9),
    (3, 5, 7),
]


def gagnant(plateau):
    for a, b, c in LIGNES_GAGNANTES:
        if plateau[a] != " " and plateau[a] == plateau[b] == plateau[c]:
            return plateau[a]

    if all(plateau[i] != " " for i in range(1, 10)):
        return "nul"

    return None


def minimax(plateau, tour_robot, robot, humain):
    res = gagnant(plateau)

    if res == robot:
        return 1
    if res == humain:
        return -1
    if res == "nul":
        return 0

    scores = []

    for i in range(1, 10):
        if plateau[i] == " ":
            plateau[i] = robot if tour_robot else humain
            scores.append(
                minimax(plateau, not tour_robot, robot, humain)
            )
            plateau[i] = " "

    return max(scores) if tour_robot else min(scores)


def coup_robot(plateau, robot, humain):
    meilleur = None
    meilleur_score = -2

    for i in range(1, 10):
        if plateau[i] == " ":
            plateau[i] = robot
            score = minimax(plateau, False, robot, humain)
            plateau[i] = " "

            if score > meilleur_score:
                meilleur = i
                meilleur_score = score

    return meilleur


def afficher(plateau):
    p = plateau
    print(
        f"\n {p[1]} | {p[2]} | {p[3]}"
        "\n---+---+---"
        f"\n {p[4]} | {p[5]} | {p[6]}"
        "\n---+---+---"
        f"\n {p[7]} | {p[8]} | {p[9]}\n"
    )


def saisie_humain(plateau):
    while True:
        saisie = input("Votre case (1-9) : ").strip()

        if (
            saisie.isdigit()
            and 1 <= int(saisie) <= 9
            and plateau[int(saisie)] == " "
        ):
            return int(saisie)

        print("Case invalide ou déjà occupée.")


# =====================================================================
# ================== PROGRAMME PRINCIPAL ===============================
# =====================================================================

def main():
    humain = "X"
    robot = "O"
    plateau = {i: " " for i in range(1, 10)}
    pions_humain = 0
    pions_robot = 0
    machine = Machine()

    try:
        if MODE == "serial":
            machine.envoyer(gcode_init())

        tour_humain = input(
            "Voulez-vous commencer ? (o/n) : "
        ).lower() == "o"

        while gagnant(plateau) is None:
            afficher(plateau)

            if tour_humain:
                case = saisie_humain(plateau)
                plateau[case] = humain

                if not HUMAIN_POSE_SEUL:
                    machine.envoyer(
                        gcode_prendre_poser(
                            RESERVE_HUMAIN[pions_humain],
                            POSITIONS_CASES[case],
                        )
                    )
                    pions_humain += 1
            else:
                case = coup_robot(plateau, robot, humain)
                print(f"Le robot joue en case {case}")
                plateau[case] = robot
                machine.envoyer(
                    gcode_prendre_poser(
                        RESERVE_ROBOT[pions_robot],
                        POSITIONS_CASES[case],
                    )
                )
                pions_robot += 1

            tour_humain = not tour_humain

        afficher(plateau)
        resultat = gagnant(plateau)

        if resultat == "nul":
            print("Match nul !")
        elif resultat == humain:
            print("Vous avez gagné !")
        else:
            print("Le robot a gagné !")
    finally:
        machine.fermer()


if __name__ == "__main__":
    main()
```

## Matériel

- Pièces imprimées en 3D (voir les fichiers dans le repo)
- Plaque de contreplaqué 3 mm découpée au laser
- Tournevis, pince, fer à souder

## Procédure

1. **Ébavurer** les pièces imprimées.
2. **Vérifier** les dimensions critiques au pied à coulisse.
3. **Poncer** les chants de la découpe laser si nécessaire.

{: .a_modifier }
> Ajoutez une photo par action importante : placez-la dans `docs/assets/images/` et
> insérez-la avec `![Description](../assets/images/ma-photo.jpg)` (moins de **2 Mo** par image).

## Points d'attention

- Portez les équipements de protection adaptés à chaque machine.
