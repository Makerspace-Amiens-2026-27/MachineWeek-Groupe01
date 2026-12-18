#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
  MORPION CNC  -  Vevor 3018 (GRBL) + pompe à vide / ventouse, piloté via UGS
===============================================================================

Principe
--------
- Un joueur HUMAIN entre ses coups au clavier (cases 1 à 9).
- Un ROBOT autonome (IA minimax) choisit ses coups.
- Pour chaque coup, le programme génère le G-code de "prise et dépose" :
  la ventouse va chercher une pièce dans la réserve du joueur, l'aspire
  (pompe ON), la transporte au-dessus de la case, la dépose (pompe OFF).
- Le G-code est envoyé AUTOMATIQUEMENT à la machine.

Modes d'envoi (MODE_ENVOI ci-dessous, ou option --mode) :
  "ugs"        -> envoi dans UGS via son Pendant web (API HTTP). UGS reste
                  ouvert et connecté à la fraiseuse ; vous voyez tout dans UGS.
  "serie"      -> envoi direct au contrôleur GRBL par le port USB (pyserial).
                  UGS doit alors être DÉCONNECTÉ (un seul logiciel par port).
  "fichier"    -> écrit un fichier .nc par coup ; vous l'ouvrez et le lancez
                  dans UGS, puis vous appuyez sur Entrée.
  "simulation" -> affiche simplement le G-code (aucune machine nécessaire).

Câblage de la pompe
-------------------
Sur la carte de la 3018, la pompe se branche à la place du moteur de broche :
  M3 S1000 = pompe ON      M5 = pompe OFF
Vérifiez dans GRBL :  $32=0  (mode laser désactivé, sinon M3 ne s'active que
pendant les mouvements G1)  et  $30=1000  (vitesse broche max = S1000).

Dépendances :
  pip install requests      (mode "ugs")
  pip install pyserial      (mode "serie")

Interface graphique (recommandé) :
  python morpion_cnc_gui.py                -> fenêtre de jeu + menu Debug
                                              (même dossier que ce fichier)

Utilisation en ligne de commande :
  python morpion_cnc.py                    -> jouer (mode défini plus bas)
  python morpion_cnc.py --mode simulation  -> tester sans machine
  python morpion_cnc.py --calibrer         -> vérifier les positions des cases
  python morpion_cnc.py --test-pompe       -> tester la pompe
  python morpion_cnc.py --niveau facile    -> IA plus gentille
===============================================================================
"""

import argparse
import math
import os
import random
import re
import sys
import time
from datetime import datetime

# Version du moteur (l'interface graphique vérifie qu'elle est compatible)
VERSION_MOTEUR = 3


# #############################################################################
# #                                                                           #
# #          PARTIE À COMPLÉTER : POSITIONS DU SOCLE DE JEU                   #
# #                                                                           #
# #############################################################################
#
# POINT ZÉRO DU SOCLE
# -------------------
# Toutes les positions ci-dessous sont RELATIVES au point zéro du socle :
# un repère physique choisi sur le socle (conseil : le centre de la case 5,
# marqué d'une croix). Les hauteurs Z sont relatives au dessus du socle.
#
# POINT_ZERO = coordonnées de ce repère dans le repère de TRAVAIL d'UGS
# (Work / G54). Le G-code envoyé = POINT_ZERO + position relative.
#
#  - Si vous faites le zéro d'UGS exactement sur le repère (ventouse au-dessus
#    de la croix pour X Y, posée sur le socle pour Z), laissez (0, 0, 0).
#  - Si vous refaites le zéro AILLEURS, l'interface graphique adapte
#    POINT_ZERO toute seule (zéro fait avec ses boutons, ou fait dans UGS
#    pendant que l'interface est connectée). Après avoir éteint la machine,
#    re-zéro sur le repère, ou utilisez dans Debug → Point zéro le bouton
#    « Le repère est ici ».
#
# Méthode conseillée pour la première calibration :
#   1. Ventouse au-dessus de la croix : zéro X Y. Ventouse posée sur le socle :
#      zéro Z.  (dans UGS, ou Debug → Point zéro → « Faire le zéro ici »)
#   2. Debug → Positions : amenez la ventouse sur chaque case / réserve et
#      cliquez « Enregistrer la position ACTUELLE ici ».
#   3. Vérifiez (visite guidée), cochez « Positions validées » et
#      « Enregistrer dans morpion_cnc.py ».
#   (Sans interface : relevez les valeurs "Work" d'UGS, retranchez POINT_ZERO,
#    et vérifiez avec  python morpion_cnc.py --calibrer)
#
# Numérotation des cases (vue de dessus, côté joueur humain en bas) :
#
#        1 | 2 | 3          (fond de la machine, Y grand)
#       ---+---+---
#        4 | 5 | 6
#       ---+---+---
#        7 | 8 | 9          (avant de la machine, Y petit)
#
# !!! LES VALEURS CI-DESSOUS SONT DES EXEMPLES : REMPLACEZ-LES !!!

#            (X,    Y,    Z)  dans le repère de travail d'UGS
POINT_ZERO = (-220.219, -1.793, -26.003)

# Positions relatives au point zéro (ici : centre de la case 5 = 0, 0)
#            case : (X,     Y)
CASES = {
    1: (115.00, -40.00),
    2: (155.00, -40.00),
    3: (190.00, -40.00),
    4: (116.00, -76.00),
    5: (156.00, -76.00),
    6: (191.00, -76.00),
    7: (116.00, -114.00),
    8: (156.00, -111.00),
    9: (191.00, -111.00),
}

# Réserve des pièces du joueur HUMAIN (5 emplacements, pris dans l'ordre)
RESERVE_HUMAIN = [
    (231.00, -154.00),
    (231.00, -119.00),
    (231.00, -88.00),
    (231.00, -54.00),
    (231.00, -20.00),
]

# Réserve des pièces du ROBOT (5 emplacements, pris dans l'ordre)
RESERVE_ROBOT = [
    (76.00, -20.00),
    (76.00, -55.00),
    (76.00, -90.00),
    (76.00, -125.00),
    (76.00, -160.00),
]

# Hauteurs Z (mm, relatives au point zéro = dessus du socle)
Z_SECURITE = 15.0   # hauteur de déplacement (au-dessus de TOUTES les pièces)
Z_RESERVE  = 1.0    # hauteur où la ventouse saisit une pièce dans la réserve
Z_CASE     = 1.0    # hauteur où la ventouse dépose une pièce sur une case
                    # (= hauteur du dessus de la pièce posée, -0,5 mm environ
                    #  pour bien écraser la ventouse)

# Position de repos, relative au point zéro (libère la vue du plateau)
POSITION_PARKING = (156.00, -55.00)

# Mettre à True une fois les positions vérifiées avec --calibrer
POSITIONS_VALIDEES = True

# #############################################################################
# #                    FIN DE LA PARTIE À COMPLÉTER                           #
# #############################################################################


# =============================================================================
#  RÉGLAGES MACHINE / POMPE  (à ajuster si besoin)
# =============================================================================

# Commandes G-code de la pompe (pompe branchée sur la sortie broche)
POMPE_ON  = ['M3 S1000']
POMPE_OFF = ['M5']
# Exemple si vous ajoutez une électrovanne de mise à l'air sur la sortie
# "coolant" (M8/M9) :   POMPE_OFF = ["M5", "M8", "G4 P0.3", "M9"]

TEMPO_ASPIRATION = 0.8   # s : attente après pompe ON (le vide se fait)
TEMPO_RELACHE    = 0.6   # s : attente après pompe OFF (la pièce se décolle)

# Vitesses (mm/min)
F_XY_VIDE   = 1500   # déplacement à vide
F_XY_CHARGE = 1000   # déplacement avec une pièce (plus doux = pas de chute)
F_Z         = 400    # montée / descente

# =============================================================================
#  RÉGLAGES CONNEXION
# =============================================================================

MODE_ENVOI = "ugs"            # "ugs", "serie", "fichier" ou "simulation"

# Mode "ugs" : activez le Pendant web dans UGS (port 8080 par défaut)
UGS_URL = "http://localhost:8080"
UGS_LIGNE_PAR_LIGNE = False   # True si UGS refuse les blocs de plusieurs lignes

# Mode "serie" : port USB de la 3018 (Windows "COM3", Linux "/dev/ttyUSB0")
PORT_SERIE = "COM3"
VITESSE_SERIE = 115200

# Mode "fichier"
DOSSIER_FICHIERS = "gcode_morpion"

# =============================================================================
#  RÉGLAGES DU JEU
# =============================================================================

SYMBOLE_HUMAIN = "X"
SYMBOLE_ROBOT = "O"
NIVEAU_IA = "difficile"         # "facile", "moyen" ou "difficile" (imbattable)
ROBOT_POSE_PIECES_HUMAIN = True # True : la machine pose aussi les pièces de
                                # l'humain. False : l'humain pose sa pièce à la
                                # main et tape seulement le numéro de la case.


# =============================================================================
#  LOGIQUE DU MORPION
# =============================================================================

LIGNES_GAGNANTES = [
    (1, 2, 3), (4, 5, 6), (7, 8, 9),   # lignes
    (1, 4, 7), (2, 5, 8), (3, 6, 9),   # colonnes
    (1, 5, 9), (3, 5, 7),              # diagonales
]


class Plateau:
    def __init__(self):
        self.cases = {i: None for i in range(1, 10)}

    def libres(self):
        return [i for i, v in self.cases.items() if v is None]

    def jouer(self, case, symbole):
        if self.cases[case] is not None:
            raise ValueError(f"La case {case} est déjà occupée")
        self.cases[case] = symbole

    def annuler(self, case):
        self.cases[case] = None

    def gagnant(self):
        for a, b, c in LIGNES_GAGNANTES:
            s = self.cases[a]
            if s is not None and s == self.cases[b] == self.cases[c]:
                return s
        return None

    def plein(self):
        return all(v is not None for v in self.cases.values())

    def termine(self):
        return self.gagnant() is not None or self.plein()

    def afficher(self):
        def c(i):
            return self.cases[i] if self.cases[i] else str(i)
        print()
        print(f"   {c(1)} | {c(2)} | {c(3)}")
        print("  ---+---+---")
        print(f"   {c(4)} | {c(5)} | {c(6)}")
        print("  ---+---+---")
        print(f"   {c(7)} | {c(8)} | {c(9)}")
        print()


class IARobot:
    """Joueur autonome. Niveau 'difficile' = minimax complet (imbattable)."""

    def __init__(self, symbole, adversaire, niveau="difficile"):
        self.symbole = symbole
        self.adversaire = adversaire
        self.niveau = niveau

    def choisir(self, plateau):
        libres = plateau.libres()
        if self.niveau == "facile":
            # Gagne si c'est possible, sinon joue au hasard
            gagnant = self._coup_gagnant(plateau, self.symbole)
            return gagnant if gagnant else random.choice(libres)
        if self.niveau == "moyen" and random.random() < 0.4:
            return random.choice(libres)
        return random.choice(self._meilleurs_coups(plateau))

    def _coup_gagnant(self, plateau, symbole):
        for c in plateau.libres():
            plateau.jouer(c, symbole)
            ok = plateau.gagnant() == symbole
            plateau.annuler(c)
            if ok:
                return c
        return None

    def scores(self, plateau):
        """Score minimax de chaque case libre (>0 : le robot gagne,
        <0 : le robot perd, 0 : nul) - utilisé aussi par le panneau Debug."""
        scores = {}
        for c in plateau.libres():
            plateau.jouer(c, self.symbole)
            scores[c] = self._minimax(plateau, False, 1, -math.inf, math.inf)
            plateau.annuler(c)
        return scores

    def _meilleurs_coups(self, plateau):
        scores = self.scores(plateau)
        meilleur = max(scores.values())
        return [c for c, s in scores.items() if s == meilleur]

    def _minimax(self, plateau, tour_robot, profondeur, alpha, beta):
        g = plateau.gagnant()
        if g == self.symbole:
            return 10 - profondeur      # gagner vite
        if g == self.adversaire:
            return profondeur - 10      # perdre le plus tard possible
        if plateau.plein():
            return 0

        symbole = self.symbole if tour_robot else self.adversaire
        meilleur = -math.inf if tour_robot else math.inf
        for c in plateau.libres():
            plateau.jouer(c, symbole)
            s = self._minimax(plateau, not tour_robot, profondeur + 1, alpha, beta)
            plateau.annuler(c)
            if tour_robot:
                meilleur = max(meilleur, s)
                alpha = max(alpha, s)
            else:
                meilleur = min(meilleur, s)
                beta = min(beta, s)
            if beta <= alpha:
                break
        return meilleur


# =============================================================================
#  GÉNÉRATION DU G-CODE
# =============================================================================

class GenerateurGCode:
    """Produit les séquences G-code et estime leur durée.
    Toutes les positions reçues sont RELATIVES au point zéro du socle ;
    POINT_ZERO est ajouté au moment d'écrire le G-code."""

    def __init__(self):
        self.x, self.y, self.z = 0.0, 0.0, Z_SECURITE   # relatives
        self.duree = 0.0

    # --- petites briques -----------------------------------------------------
    def _xy(self, x, y, f):
        d = math.hypot(x - self.x, y - self.y)
        self.duree += d / f * 60
        self.x, self.y = x, y
        return f"G1 X{x + POINT_ZERO[0]:.3f} Y{y + POINT_ZERO[1]:.3f} F{f}"

    def _z(self, z, f=None):
        f = f or F_Z
        self.duree += abs(z - self.z) / f * 60
        self.z = z
        return f"G1 Z{z + POINT_ZERO[2]:.3f} F{f}"

    def _tempo(self, secondes):
        self.duree += secondes
        return f"G4 P{secondes:.2f}"     # GRBL : P en secondes

    def _reset(self):
        self.duree = 0.0

    # --- séquences complètes -------------------------------------------------
    def entete(self):
        self._reset()
        lignes = ["(Initialisation)", "G21", "G90", "G17", "G94"]
        lignes += POMPE_OFF
        lignes.append(self._z(Z_SECURITE))
        return lignes, self.duree

    def prendre_poser(self, depart, z_prise, arrivee, z_depose, commentaire=""):
        """Va chercher une pièce en 'depart' et la pose en 'arrivee'."""
        self._reset()
        L = []
        if commentaire:
            L.append(f"({commentaire})")
        # Prise
        L.append(self._z(Z_SECURITE))
        L.append(self._xy(*depart, F_XY_VIDE))
        L.append(self._z(z_prise))
        L += POMPE_ON
        L.append(self._tempo(TEMPO_ASPIRATION))
        L.append(self._z(Z_SECURITE))
        # Transport
        L.append(self._xy(*arrivee, F_XY_CHARGE))
        # Dépose
        L.append(self._z(z_depose))
        L += POMPE_OFF
        L.append(self._tempo(TEMPO_RELACHE))
        L.append(self._z(Z_SECURITE))
        return L, self.duree

    def aller_a(self, pos, z, commentaire=""):
        self._reset()
        L = [f"({commentaire})"] if commentaire else []
        L.append(self._z(Z_SECURITE))
        L.append(self._xy(*pos, F_XY_VIDE))
        if z != Z_SECURITE:
            L.append(self._z(z))
        return L, self.duree

    def remonter(self):
        self._reset()
        return [self._z(Z_SECURITE)], self.duree

    def test_pompe(self, secondes=2.0):
        self._reset()
        L = ["(Test pompe)"] + POMPE_ON + [self._tempo(secondes)] + POMPE_OFF
        return L, self.duree

    def pompe(self, allumer):
        self._reset()
        return list(POMPE_ON if allumer else POMPE_OFF), 0.0

    def jog(self, dx=0.0, dy=0.0, dz=0.0, f=1000):
        """Déplacement relatif manuel (commande GRBL $J=)."""
        self._reset()
        self.duree = math.sqrt(dx * dx + dy * dy + dz * dz) / f * 60
        self.x += dx
        self.y += dy
        self.z += dz
        mots = "".join(f" {a}{v:.3f}" for a, v in (("X", dx), ("Y", dy), ("Z", dz)) if v)
        return [f"$J=G91 G21{mots} F{f}"], self.duree

    def synchroniser(self, pos):
        """Recale la position supposée sur la position lue sur la machine
        (pos = coordonnées de travail UGS)."""
        if pos:
            self.x, self.y, self.z = (p - z0 for p, z0 in zip(pos, POINT_ZERO))

    def faire_zero(self, axes="XY"):
        """G-code qui place le zéro de travail (G54) à la position actuelle."""
        self._reset()
        mots = " ".join(f"{a}0" for a in axes)
        return [f"G10 L20 P1 {mots}"], 0.0


# =============================================================================
#  POINT ZÉRO : conversions et décalages
# =============================================================================

def vers_ugs(pos):
    """Position relative au point zéro -> coordonnées de travail UGS (X, Y)."""
    return (pos[0] + POINT_ZERO[0], pos[1] + POINT_ZERO[1])


def depuis_ugs(pos):
    """Coordonnées de travail UGS (X, Y) -> position relative au point zéro."""
    return (round(pos[0] - POINT_ZERO[0], 3), round(pos[1] - POINT_ZERO[1], 3))


def changer_point_zero(nouveau, garder_place=False):
    """Change POINT_ZERO.
    garder_place=False : les positions suivent le point zéro (elles restent
        identiques par rapport au repère : cas normal après un nouveau zéro).
    garder_place=True : les positions restent au même endroit sur la machine
        (leurs valeurs relatives sont recalculées)."""
    global POINT_ZERO, POSITION_PARKING, Z_SECURITE, Z_RESERVE, Z_CASE
    nouveau = tuple(round(float(v), 3) for v in nouveau)
    if garder_place:
        dx, dy, dz = (a - n for a, n in zip(POINT_ZERO, nouveau))
        dep = lambda p: (round(p[0] + dx, 3), round(p[1] + dy, 3))
        for k in CASES:
            CASES[k] = dep(CASES[k])
        RESERVE_HUMAIN[:] = [dep(p) for p in RESERVE_HUMAIN]
        RESERVE_ROBOT[:] = [dep(p) for p in RESERVE_ROBOT]
        POSITION_PARKING = dep(POSITION_PARKING)
        Z_SECURITE, Z_RESERVE, Z_CASE = (round(z + dz, 3) for z in (Z_SECURITE, Z_RESERVE, Z_CASE))
    POINT_ZERO = nouveau


def decaler_point_zero(delta):
    """Le zéro de travail a été refait : delta = ancien WCO - nouveau WCO.
    Le repère physique n'a pas bougé, ses coordonnées de travail changent."""
    changer_point_zero(tuple(p + d for p, d in zip(POINT_ZERO, delta)))


def nettoyer(lignes):
    """Retire commentaires et lignes vides avant envoi à la machine."""
    propre = []
    for l in lignes:
        l = re.sub(r"\(.*?\)", "", l).split(";")[0].strip()
        if l:
            propre.append(l)
    return propre


# =============================================================================
#  ENVOI À LA MACHINE
# =============================================================================

class ErreurMachine(Exception):
    pass


class EnvoiBase:
    """Base commune des modes d'envoi.
    Les attributs 'journal', 'confirmer' et 'attendre_utilisateur' peuvent être
    remplacés (l'interface graphique les redirige vers ses fenêtres)."""
    nom = "base"

    def __init__(self):
        self.journal = print
        self.confirmer = lambda q: input(q + " (o/n) ").strip().lower() == "o"
        self.attendre_utilisateur = lambda msg: input(msg)
        self.abandon = False          # passé à True par l'arrêt d'urgence

    def _verifier_abandon(self):
        if self.abandon:
            raise ErreurMachine("Arrêt d'urgence : action interrompue.")

    def _dormir(self, secondes):
        fin = time.time() + secondes
        while time.time() < fin:
            self._verifier_abandon()
            time.sleep(min(0.1, max(0.0, fin - time.time())))

    def rearmer(self):
        """À appeler après un arrêt d'urgence, pour accepter de nouveau
        des commandes."""
        self.abandon = False

    def connecter(self):
        pass

    def executer(self, lignes, titre, duree):
        raise NotImplementedError

    def lire_etat(self):
        """Retourne {"etat": str, "pos": (x, y, z) travail ou None,
                     "wco": (x, y, z) décalage du zéro de travail ou None}."""
        return {"etat": "inconnu", "pos": None, "wco": None}

    def envoyer_brut(self, ligne):
        """Console Debug : envoie une ligne telle quelle, retourne la réponse."""
        self.executer([ligne], f"Console : {ligne}", 1.0)
        return []

    def arret_urgence(self):
        self.abandon = True

    def fermer(self):
        pass


class EnvoiSimulation(EnvoiBase):
    nom = "simulation"

    def __init__(self):
        super().__init__()
        self.facteur_temps = 0.0      # 0.1 = attend 10 % de la durée estimée
        self.mpos = [0.0, 0.0, Z_SECURITE]   # position machine simulée
        self.wco = [0.0, 0.0, 0.0]           # zéro de travail simulé

    def connecter(self):
        self.journal("[SIMULATION] Aucun envoi réel : le G-code est seulement affiché.")

    def _suivre(self, ligne):
        """Simule G0/G1 (absolus en repère de travail), $J= (relatifs) et
        G10 L20 / G92 (nouveau zéro de travail)."""
        mots = re.findall(r"([XYZ])(-?\d+\.?\d*)", ligne)
        if ligne.startswith("$J="):
            for axe, val in mots:
                self.mpos["XYZ".index(axe)] += float(val)
        elif re.search(r"\bG10\b.*\bL20\b", ligne) or re.search(r"\bG92\b", ligne):
            for axe, val in mots:
                i = "XYZ".index(axe)
                self.wco[i] = self.mpos[i] - float(val)
        elif re.search(r"\bG0?[01]\b", ligne):
            for axe, val in mots:
                i = "XYZ".index(axe)
                self.mpos[i] = float(val) + self.wco[i]

    def executer(self, lignes, titre, duree):
        self._verifier_abandon()
        self.journal(f"----- G-code : {titre}  (~{duree:.1f} s) -----")
        for l in lignes:
            self.journal("   " + l)
            self._suivre(l)
        if self.facteur_temps:
            self._dormir(duree * self.facteur_temps)

    def lire_etat(self):
        pos = tuple(round(m - w, 4) for m, w in zip(self.mpos, self.wco))
        return {"etat": "Idle (simulation)", "pos": pos, "wco": tuple(self.wco)}

    def envoyer_brut(self, ligne):
        self._suivre(ligne)
        self.journal(f"[SIMULATION] > {ligne}")
        return ["ok (simulation)"]


class EnvoiFichier(EnvoiBase):
    nom = "fichier"

    def __init__(self, dossier=DOSSIER_FICHIERS):
        super().__init__()
        self.dossier = dossier
        self.compteur = 0

    def connecter(self):
        os.makedirs(self.dossier, exist_ok=True)
        self.journal(f"[FICHIER] Les fichiers G-code seront écrits dans : "
                     f"{os.path.abspath(self.dossier)}")

    def executer(self, lignes, titre, duree):
        self._verifier_abandon()
        self.compteur += 1
        nom = re.sub(r"[^A-Za-z0-9_-]+", "_", titre).strip("_")[:40]
        chemin = os.path.join(self.dossier, f"{self.compteur:03d}_{nom}.nc")
        with open(chemin, "w", encoding="ascii", errors="replace") as f:
            f.write(f"(Morpion CNC - {titre} - {datetime.now():%Y-%m-%d %H:%M:%S})\n")
            f.write("\n".join(lignes) + "\n")
        self.journal(f"[FICHIER] Écrit : {chemin}")
        self.attendre_utilisateur(
            f"Ouvrez et lancez dans UGS :\n{os.path.abspath(chemin)}\n"
            f"(durée estimée ~{duree:.0f} s)\n\n"
            "Validez quand la machine a terminé.")
        self._verifier_abandon()

    def lire_etat(self):
        return {"etat": "mode fichier (voir UGS)", "pos": None, "wco": None}

    def arret_urgence(self):
        super().arret_urgence()
        self.journal("Arrêtez la machine depuis UGS (bouton Stop / Reset).")


class EnvoiUGS(EnvoiBase):
    """Envoi via l'API HTTP du Pendant web d'UGS.
    Endpoints utilisés :
      POST /api/v1/machine/sendGcode   {"commands": "ligne1\\nligne2..."}
      GET  /api/v1/status/getStatus    -> {"state": "IDLE" | "RUN" | ...,
                                           "workCoord": {...}, ...}
      GET  /api/v1/machine/softReset
    """
    nom = "ugs"

    def __init__(self, url=None, ligne_par_ligne=None):
        super().__init__()
        self.url = (url or UGS_URL).rstrip("/")
        self.ligne_par_ligne = UGS_LIGNE_PAR_LIGNE if ligne_par_ligne is None else ligne_par_ligne
        self.session = None

    def connecter(self):
        try:
            import requests
        except ImportError:
            raise ErreurMachine("Module 'requests' manquant : pip install requests")
        self.session = requests.Session()
        try:
            etat = self._etat()
        except Exception as e:
            raise ErreurMachine(
                f"Impossible de joindre le Pendant UGS sur {self.url}.\n"
                f"  -> UGS est-il ouvert, et le Pendant web démarré ?\n  ({e})")
        if etat in ("", "UNKNOWN", "DISCONNECTED", "CONNECTING"):
            raise ErreurMachine(
                f"UGS répond, mais la machine n'est pas connectée (état : "
                f"'{etat or 'vide'}'). Connectez la 3018 dans UGS.")
        if "ALARM" in etat:
            self.journal("[UGS] ATTENTION : machine en ALARME. Déverrouillez-la "
                         "($X / Unlock) avant de jouer.")
        self.journal(f"[UGS] Connecté au Pendant {self.url} - état machine : {etat}")

    def lire_etat(self):
        import requests
        r = requests.get(f"{self.url}/api/v1/status/getStatus", timeout=3)
        r.raise_for_status()
        d = r.json()

        def xyz(champ):
            c = d.get(champ)
            if not isinstance(c, dict):
                return None
            try:
                return tuple(float(c.get(k, c.get(k.upper()))) for k in "xyz")
            except (TypeError, ValueError):
                return None
        pos, mpos = xyz("workCoord"), xyz("machineCoord")
        wco = tuple(round(m - w, 4) for m, w in zip(mpos, pos)) if pos and mpos else None
        return {"etat": str(d.get("state", "")).upper(), "pos": pos, "wco": wco}

    def _etat(self):
        return self.lire_etat()["etat"]

    def _post(self, lignes):
        self._verifier_abandon()
        r = self.session.post(f"{self.url}/api/v1/machine/sendGcode",
                              json={"commands": "\n".join(lignes)}, timeout=10)
        if r.status_code >= 400:
            raise ErreurMachine(f"UGS a refusé les commandes (HTTP "
                                f"{r.status_code}) : {r.text[:200]}")

    def _attendre_idle(self, delai_min, timeout, nb_idle=3):
        self._dormir(delai_min)
        fin = time.time() + timeout
        idle_consecutifs = 0
        while time.time() < fin:
            self._verifier_abandon()
            etat = self._etat()
            if "ALARM" in etat:
                raise ErreurMachine("ALARME machine signalée par UGS !")
            if etat == "IDLE":
                idle_consecutifs += 1
                if idle_consecutifs >= nb_idle:
                    return
            else:
                idle_consecutifs = 0
            time.sleep(0.2)
        raise ErreurMachine("Délai dépassé : la machine n'est pas revenue "
                            "à l'état IDLE.")

    def executer(self, lignes, titre, duree):
        lignes = nettoyer(lignes)
        self.journal(f"[UGS] {titre} ({len(lignes)} lignes, ~{duree:.0f} s)")
        self._attendre_idle(0, 30, nb_idle=1)      # rien ne doit tourner avant
        if self.ligne_par_ligne:
            for l in lignes:
                self._post([l])
                m = re.match(r"G4\s*P([\d.]+)", l)
                self._attendre_idle(0.3 + (float(m.group(1)) if m else 0), 120)
        else:
            self._post(lignes)
            self._attendre_idle(0.5 + duree * 0.7, duree * 3 + 30)

    def envoyer_brut(self, ligne):
        self._post([ligne])
        self._attendre_idle(0.3, 120)
        return ["(envoyé à UGS - la réponse s'affiche dans la console d'UGS)"]

    def arret_urgence(self):
        super().arret_urgence()
        try:
            import requests
            requests.get(f"{self.url}/api/v1/machine/softReset", timeout=2)
            self.journal("[UGS] Soft reset envoyé (arrêt machine + pompe).")
        except Exception:
            self.journal("!!! Impossible d'envoyer l'arrêt : utilisez le bouton "
                         "Stop/Reset d'UGS !")

    def fermer(self):
        if self.session:
            self.session.close()


class EnvoiSerieGRBL(EnvoiBase):
    """Envoi direct au GRBL de la 3018 par USB (UGS doit être déconnecté)."""
    nom = "serie"

    def __init__(self, port=None, vitesse=None):
        super().__init__()
        self.port = port or PORT_SERIE
        self.vitesse = vitesse or VITESSE_SERIE
        self.ser = None
        self.wco = None               # décalage machine -> travail (GRBL)

    def connecter(self):
        try:
            import serial
        except ImportError:
            raise ErreurMachine("Module 'pyserial' manquant : pip install pyserial")
        try:
            self.ser = serial.Serial(self.port, self.vitesse, timeout=1)
        except Exception as e:
            raise ErreurMachine(f"Port {self.port} inaccessible ({e}).\n"
                                "  -> UGS est-il encore connecté au port ?")
        self.ser.write(b"\r\n\r\n")
        time.sleep(2)                      # GRBL redémarre à l'ouverture
        self.ser.reset_input_buffer()
        etat = self.lire_etat()["etat"]
        self.journal(f"[SÉRIE] Connecté à {self.port} - état GRBL : {etat}")
        if etat.startswith("Alarm"):
            if not self.confirmer("GRBL est en ALARME. Envoyer $X pour déverrouiller ?"):
                raise ErreurMachine("Machine en alarme, arrêt.")
            self._ligne("$X")

    def _ligne(self, ligne, timeout=180, strict=True):
        """Envoie une ligne, attend 'ok' ; retourne toutes les réponses."""
        self._verifier_abandon()
        self.ser.write((ligne + "\n").encode("ascii"))
        reponses = []
        fin = time.time() + timeout
        while time.time() < fin:
            self._verifier_abandon()
            rep = self.ser.readline().decode("ascii", errors="ignore").strip()
            if not rep:
                continue
            reponses.append(rep)
            if rep == "ok":
                return reponses
            if rep.startswith("error") or rep.startswith("ALARM"):
                if strict:
                    raise ErreurMachine(f"GRBL : '{rep}' sur la ligne '{ligne}'")
                return reponses
        raise ErreurMachine(f"Pas de réponse de GRBL pour '{ligne}'")

    def _statut_brut(self):
        self.ser.write(b"?")
        fin = time.time() + 2
        while time.time() < fin:
            rep = self.ser.readline().decode("ascii", errors="ignore").strip()
            if rep.startswith("<"):
                return rep
        return ""

    def lire_etat(self):
        brut = self._statut_brut()
        if not brut:
            return {"etat": "Inconnu", "pos": None, "wco": None}
        champs = brut.strip("<>").split("|")
        etat = champs[0].split(":")[0]             # "Hold:0" -> "Hold"
        mpos = wpos = None
        for champ in champs[1:]:
            cle, _, val = champ.partition(":")
            try:
                valeurs = [float(v) for v in val.split(",")[:3]]
            except ValueError:
                continue
            if cle == "MPos":
                mpos = valeurs
            elif cle == "WPos":
                wpos = valeurs
            elif cle == "WCO":
                self.wco = valeurs
        if wpos is None and mpos is not None and self.wco is not None:
            wpos = [m - w for m, w in zip(mpos, self.wco)]
        return {"etat": etat, "pos": tuple(wpos) if wpos else None,
                "wco": tuple(self.wco) if self.wco is not None else None}

    def executer(self, lignes, titre, duree):
        lignes = nettoyer(lignes)
        self.journal(f"[SÉRIE] {titre} ({len(lignes)} lignes, ~{duree:.0f} s)")
        for l in lignes:
            self._ligne(l)
        fin = time.time() + duree * 3 + 30
        while time.time() < fin:
            self._verifier_abandon()
            etat = self.lire_etat()["etat"]
            if etat.startswith("Alarm"):
                raise ErreurMachine("ALARME GRBL !")
            if etat == "Idle":
                return
            time.sleep(0.2)
        raise ErreurMachine("Délai dépassé : la machine n'est pas revenue "
                            "à l'état Idle.")

    def envoyer_brut(self, ligne):
        if ligne == "?":
            return [self._statut_brut()]
        if ligne in ("!", "~"):                    # pause / reprise temps réel
            self.ser.write(ligne.encode("ascii"))
            return ["(commande temps réel envoyée)"]
        return self._ligne(ligne, strict=False)

    def arret_urgence(self):
        super().arret_urgence()
        if self.ser:
            self.ser.write(b"\x18")        # Ctrl-X = soft reset GRBL
            self.journal("[SÉRIE] Soft reset envoyé (arrêt machine + pompe).")

    def fermer(self):
        if self.ser:
            self.ser.close()


def creer_envoi(mode):
    return {
        "ugs": EnvoiUGS,
        "serie": EnvoiSerieGRBL,
        "fichier": EnvoiFichier,
        "simulation": EnvoiSimulation,
    }[mode]()


# =============================================================================
#  ROBOT : relie le jeu, le G-code et la machine
# =============================================================================

class RobotMorpion:
    def __init__(self, envoi):
        self.envoi = envoi
        self.gen = GenerateurGCode()
        self.reserves = {SYMBOLE_HUMAIN: RESERVE_HUMAIN,
                         SYMBOLE_ROBOT: RESERVE_ROBOT}
        self.nouvelle_partie()

    def nouvelle_partie(self):
        self.index_reserve = {SYMBOLE_HUMAIN: 0, SYMBOLE_ROBOT: 0}
        self.origine = {}     # case -> (symbole, index dans la réserve)

    def initialiser(self):
        lignes, d = self.gen.entete()
        self.envoi.executer(lignes, "Initialisation", d)

    def poser(self, symbole, case):
        i = self.index_reserve[symbole]
        reserve = self.reserves[symbole]
        if i >= len(reserve):
            raise ErreurMachine(f"Plus de pièce '{symbole}' dans la réserve !")
        titre = f"{symbole} reserve {i + 1} vers case {case}"
        lignes, d = self.gen.prendre_poser(reserve[i], Z_RESERVE,
                                           CASES[case], Z_CASE, titre)
        self.envoi.executer(lignes, titre, d)
        self.index_reserve[symbole] += 1
        self.origine[case] = (symbole, i)

    def noter_pose_manuelle(self, symbole, case):
        """L'humain a posé sa pièce à la main (prise dans sa réserve)."""
        self.origine[case] = (symbole, self.index_reserve[symbole])
        self.index_reserve[symbole] += 1

    def ranger_plateau(self):
        """Remet chaque pièce du plateau à son emplacement de réserve."""
        for case, (symbole, i) in sorted(self.origine.items()):
            titre = f"Rangement case {case} vers reserve {symbole} {i + 1}"
            lignes, d = self.gen.prendre_poser(CASES[case], Z_CASE,
                                               self.reserves[symbole][i],
                                               Z_RESERVE, titre)
            self.envoi.executer(lignes, titre, d)
            del self.origine[case]       # rangée : on ne la reprendra pas
        self.nouvelle_partie()

    def parking(self):
        lignes, d = self.gen.aller_a(POSITION_PARKING, Z_SECURITE, "Parking")
        self.envoi.executer(lignes, "Parking", d)


# =============================================================================
#  VÉRIFICATIONS, CALIBRATION, TESTS
# =============================================================================

def erreurs_configuration():
    """Liste des problèmes de configuration (vide si tout va bien)."""
    erreurs = []
    positions = [(f"case {k}", v) for k, v in CASES.items()]
    positions += [(f"réserve humain {i + 1}", p) for i, p in enumerate(RESERVE_HUMAIN)]
    positions += [(f"réserve robot {i + 1}", p) for i, p in enumerate(RESERVE_ROBOT)]
    positions += [("parking", POSITION_PARKING)]

    if sorted(CASES) != list(range(1, 10)):
        erreurs.append("CASES doit contenir exactement les cases 1 à 9.")
    for nom, p in positions:
        try:
            float(p[0]), float(p[1])
        except (TypeError, ValueError, IndexError):
            erreurs.append(f"Position invalide pour {nom} : {p}")
    try:
        assert len(POINT_ZERO) == 3
        [float(v) for v in POINT_ZERO]
    except (TypeError, ValueError, AssertionError):
        erreurs.append(f"POINT_ZERO doit contenir 3 nombres (X, Y, Z) : {POINT_ZERO}")
    if len(RESERVE_HUMAIN) < 5 or len(RESERVE_ROBOT) < 5:
        erreurs.append("Il faut au moins 5 emplacements par réserve.")
    if Z_SECURITE <= max(Z_RESERVE, Z_CASE) + 2:
        erreurs.append("Z_SECURITE doit être au moins 2 mm au-dessus de "
                       "Z_RESERVE et Z_CASE.")
    return erreurs


def verifier_configuration(mode, calibration=False):
    erreurs = erreurs_configuration()
    if erreurs:
        print("\n*** Erreurs de configuration ***")
        for e in erreurs:
            print("  - " + e)
        sys.exit(1)

    if not POSITIONS_VALIDEES and mode != "simulation":
        if calibration:
            print("\nATTENTION : positions pas encore validées. Gardez la main "
                  "près de l'arrêt d'urgence pendant la calibration.\n")
        else:
            print("\nLes positions du socle ne sont pas encore validées "
                  "(POSITIONS_VALIDEES = False).\n"
                  "  1. Complétez CASES / RESERVE_HUMAIN / RESERVE_ROBOT / Z_...\n"
                  "  2. Vérifiez avec :  python morpion_cnc.py --calibrer\n"
                  "  3. Passez POSITIONS_VALIDEES = True\n"
                  "(Pour tester sans machine : --mode simulation)")
            sys.exit(1)


def calibrer(robot):
    """Amène la ventouse au-dessus de chaque position pour vérification."""
    cibles = [(f"Case {k}", v, Z_CASE) for k, v in sorted(CASES.items())]
    cibles += [(f"Réserve HUMAIN {i + 1}", p, Z_RESERVE)
               for i, p in enumerate(RESERVE_HUMAIN)]
    cibles += [(f"Réserve ROBOT {i + 1}", p, Z_RESERVE)
               for i, p in enumerate(RESERVE_ROBOT)]
    print("\n=== CALIBRATION ===")
    print("La ventouse descend à 3 mm au-dessus de la hauteur de prise/dépose.")
    print("Entrée = suivant,  r = refaire,  q = quitter\n")
    i = 0
    while i < len(cibles):
        nom, pos, z = cibles[i]
        lignes, d = robot.gen.aller_a(pos, z + 3.0, nom)
        robot.envoi.executer(lignes, nom, d)
        ux, uy = vers_ugs(pos)
        rep = input(f"  {nom} : relatif X={pos[0]} Y={pos[1]}  (UGS X={ux:.2f} "
                    f"Y={uy:.2f})  -> OK ? ").strip().lower()
        lignes, d = robot.gen.remonter()
        robot.envoi.executer(lignes, "Remontée", d)
        if rep == "q":
            break
        if rep != "r":
            i += 1
    robot.parking()
    print("Calibration terminée. Si tout est bon : POSITIONS_VALIDEES = True")


def test_pompe(robot):
    lignes, d = robot.gen.test_pompe(2.0)
    robot.envoi.executer(lignes, "Test pompe 2 s", d)
    print("La pompe a-t-elle tourné 2 s ? Sinon vérifiez le câblage, "
          "$32=0 et $30=1000.")


# =============================================================================
#  DÉROULEMENT D'UNE PARTIE
# =============================================================================

def demander_case(plateau):
    while True:
        s = input(f"Votre coup ({SYMBOLE_HUMAIN}) - case 1 à 9, q = quitter : ")
        s = s.strip().lower()
        if s in ("q", "quitter"):
            return None
        if s.isdigit() and int(s) in plateau.libres():
            return int(s)
        print("  Case invalide ou déjà occupée.")


def jouer_partie(robot, ia):
    plateau = Plateau()
    robot.nouvelle_partie()

    rep = input("Qui commence ? (h = humain, r = robot, Entrée = au hasard) : ")
    rep = rep.strip().lower()
    tour_humain = (rep == "h") if rep in ("h", "r") else random.choice([True, False])
    print("=> " + ("Vous commencez." if tour_humain else "Le robot commence."))

    while not plateau.termine():
        plateau.afficher()
        if tour_humain:
            case = demander_case(plateau)
            if case is None:
                print("Partie abandonnée.")
                return
            if ROBOT_POSE_PIECES_HUMAIN:
                robot.poser(SYMBOLE_HUMAIN, case)
            else:
                robot.noter_pose_manuelle(SYMBOLE_HUMAIN, case)
            plateau.jouer(case, SYMBOLE_HUMAIN)
        else:
            case = ia.choisir(plateau)
            print(f"Le robot joue en case {case}.")
            robot.poser(SYMBOLE_ROBOT, case)
            plateau.jouer(case, SYMBOLE_ROBOT)
        tour_humain = not tour_humain

    plateau.afficher()
    g = plateau.gagnant()
    if g == SYMBOLE_HUMAIN:
        print("*** Bravo, vous avez gagné ! ***")
    elif g == SYMBOLE_ROBOT:
        print("*** Le robot a gagné ! ***")
    else:
        print("*** Match nul ! ***")


# =============================================================================
#  PROGRAMME PRINCIPAL
# =============================================================================

def main():
    p = argparse.ArgumentParser(description="Morpion CNC - Vevor 3018 + ventouse")
    p.add_argument("--mode", choices=["ugs", "serie", "fichier", "simulation"],
                   default=MODE_ENVOI, help="mode d'envoi du G-code")
    p.add_argument("--niveau", choices=["facile", "moyen", "difficile"],
                   default=NIVEAU_IA, help="niveau de l'IA")
    p.add_argument("--calibrer", action="store_true",
                   help="vérifier les positions des cases et réserves")
    p.add_argument("--test-pompe", action="store_true", help="tester la pompe")
    args = p.parse_args()

    verifier_configuration(args.mode, calibration=args.calibrer or args.test_pompe)

    envoi = creer_envoi(args.mode)
    try:
        envoi.connecter()
    except ErreurMachine as e:
        sys.exit(f"\n*** {e}")

    robot = RobotMorpion(envoi)
    ia = IARobot(SYMBOLE_ROBOT, SYMBOLE_HUMAIN, args.niveau)

    try:
        robot.initialiser()
        if args.calibrer:
            calibrer(robot)
        elif args.test_pompe:
            test_pompe(robot)
        else:
            print("\n========== MORPION CNC ==========")
            print(f"Vous : {SYMBOLE_HUMAIN}   Robot : {SYMBOLE_ROBOT}   "
                  f"Niveau : {args.niveau}   Envoi : {args.mode}")
            while True:
                jouer_partie(robot, ia)
                robot.parking()
                if robot.origine and input("Ranger les pièces dans les "
                                           "réserves ? (o/n) ").strip().lower() == "o":
                    robot.ranger_plateau()
                    robot.parking()
                if input("Rejouer ? (o/n) ").strip().lower() != "o":
                    break
            print("Au revoir !")
    except KeyboardInterrupt:
        print("\n\nInterruption ! Arrêt de la machine...")
        envoi.arret_urgence()
    except ErreurMachine as e:
        print(f"\n*** ERREUR MACHINE : {e}")
        envoi.arret_urgence()
    finally:
        envoi.fermer()


if __name__ == "__main__":
    main()
