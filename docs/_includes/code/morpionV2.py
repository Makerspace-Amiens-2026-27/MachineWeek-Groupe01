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

Utilisation :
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


# #############################################################################
# #                                                                           #
# #          PARTIE À COMPLÉTER : POSITIONS DU SOCLE DE JEU                   #
# #                                                                           #
# #############################################################################
#
# Toutes les coordonnées sont en mm, dans le repère de TRAVAIL (Work / G54)
# affiché par UGS.
#
# Méthode conseillée :
#   1. Dans UGS, amenez la ventouse sur le point choisi comme origine du socle
#      (par ex. le coin avant-gauche) puis "Reset Zero" sur X, Y.
#   2. Pour Z : descendez la ventouse jusqu'à toucher le dessus du socle et
#      faites "Reset Zero" sur Z  (=> Z0 = surface du socle).
#   3. Amenez la ventouse (jog) au-dessus du centre de chaque case et de chaque
#      emplacement de réserve, notez les valeurs X / Y "Work" d'UGS.
#   4. Reportez-les ci-dessous, puis vérifiez avec :
#          python morpion_cnc.py --calibrer
#   5. Quand tout est bon, passez POSITIONS_VALIDEES à True.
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

#            case : (X,     Y)
CASES = {
    1: (110.0, 130.0),
    2: (150.0, 130.0),
    3: (190.0, 130.0),
    4: (110.0,  90.0),
    5: (150.0,  90.0),
    6: (190.0,  90.0),
    7: (110.0,  50.0),
    8: (150.0,  50.0),
    9: (190.0,  50.0),
}

# Réserve des pièces du joueur HUMAIN (5 emplacements, pris dans l'ordre)
RESERVE_HUMAIN = [
    (40.0,  30.0),
    (40.0,  60.0),
    (40.0,  90.0),
    (40.0, 120.0),
    (40.0, 150.0),
]

# Réserve des pièces du ROBOT (5 emplacements, pris dans l'ordre)
RESERVE_ROBOT = [
    (260.0,  30.0),
    (260.0,  60.0),
    (260.0,  90.0),
    (260.0, 120.0),
    (260.0, 150.0),
]

# Hauteurs Z (mm, repère de travail)
Z_SECURITE = 15.0   # hauteur de déplacement (au-dessus de TOUTES les pièces)
Z_RESERVE  = 3.5    # hauteur où la ventouse saisit une pièce dans la réserve
Z_CASE     = 4.0    # hauteur où la ventouse dépose une pièce sur une case
                    # (= hauteur du dessus de la pièce posée, -0,5 mm environ
                    #  pour bien écraser la ventouse)

# Position de repos (la tête s'y range pour libérer la vue du plateau)
POSITION_PARKING = (0.0, 170.0)

# Limites de sécurité de la zone de travail (vérifiées au démarrage)
LIMITE_X = (0.0, 300.0)
LIMITE_Y = (0.0, 180.0)

# Mettre à True une fois les positions vérifiées avec --calibrer
POSITIONS_VALIDEES = False

# #############################################################################
# #                    FIN DE LA PARTIE À COMPLÉTER                           #
# #############################################################################


# =============================================================================
#  RÉGLAGES MACHINE / POMPE  (à ajuster si besoin)
# =============================================================================

# Commandes G-code de la pompe (pompe branchée sur la sortie broche)
POMPE_ON  = ["M3 S1000"]
POMPE_OFF = ["M5"]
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

    def _meilleurs_coups(self, plateau):
        scores = {}
        for c in plateau.libres():
            plateau.jouer(c, self.symbole)
            scores[c] = self._minimax(plateau, False, 1, -math.inf, math.inf)
            plateau.annuler(c)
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
    """Produit les séquences G-code et estime leur durée."""

    def __init__(self):
        self.x, self.y, self.z = 0.0, 0.0, Z_SECURITE
        self.duree = 0.0

    # --- petites briques -----------------------------------------------------
    def _xy(self, x, y, f):
        d = math.hypot(x - self.x, y - self.y)
        self.duree += d / f * 60
        self.x, self.y = x, y
        return f"G1 X{x:.3f} Y{y:.3f} F{f}"

    def _z(self, z, f=F_Z):
        self.duree += abs(z - self.z) / f * 60
        self.z = z
        return f"G1 Z{z:.3f} F{f}"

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


class EnvoiSimulation:
    nom = "simulation"

    def connecter(self):
        print("[SIMULATION] Aucun envoi réel : le G-code est seulement affiché.")

    def executer(self, lignes, titre, duree):
        print(f"\n----- G-code : {titre}  (~{duree:.1f} s) -----")
        for l in lignes:
            print("   " + l)
        print("-" * 50)

    def arret_urgence(self):
        pass

    def fermer(self):
        pass


class EnvoiFichier:
    nom = "fichier"

    def __init__(self, dossier=DOSSIER_FICHIERS):
        self.dossier = dossier
        self.compteur = 0

    def connecter(self):
        os.makedirs(self.dossier, exist_ok=True)
        print(f"[FICHIER] Les fichiers G-code seront écrits dans : "
              f"{os.path.abspath(self.dossier)}")

    def executer(self, lignes, titre, duree):
        self.compteur += 1
        nom = re.sub(r"[^A-Za-z0-9_-]+", "_", titre).strip("_")[:40]
        chemin = os.path.join(self.dossier, f"{self.compteur:03d}_{nom}.nc")
        with open(chemin, "w", encoding="ascii", errors="replace") as f:
            f.write(f"(Morpion CNC - {titre} - {datetime.now():%Y-%m-%d %H:%M:%S})\n")
            f.write("\n".join(lignes) + "\n")
        print(f"\n>>> Ouvrez et lancez dans UGS : {chemin}  (~{duree:.0f} s)")
        input(">>> Appuyez sur Entrée quand la machine a terminé... ")

    def arret_urgence(self):
        print("Arrêtez la machine depuis UGS (bouton Stop / Reset).")

    def fermer(self):
        pass


class EnvoiUGS:
    """Envoi via l'API HTTP du Pendant web d'UGS.
    Endpoints utilisés :
      POST /api/v1/machine/sendGcode   {"commands": "ligne1\\nligne2..."}
      GET  /api/v1/status/getStatus    -> {"state": "IDLE" | "RUN" | ...}
      GET  /api/v1/machine/softReset
    """
    nom = "ugs"

    def __init__(self, url=UGS_URL, ligne_par_ligne=UGS_LIGNE_PAR_LIGNE):
        self.url = url.rstrip("/")
        self.ligne_par_ligne = ligne_par_ligne
        self.session = None

    def connecter(self):
        try:
            import requests
        except ImportError:
            sys.exit("Module 'requests' manquant : pip install requests")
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
            raise ErreurMachine("La machine est en ALARME dans UGS : "
                                "déverrouillez-la ($X / Unlock) puis relancez.")
        print(f"[UGS] Connecté au Pendant {self.url} - état machine : {etat}")

    def _etat(self):
        r = self.session.get(f"{self.url}/api/v1/status/getStatus", timeout=3)
        r.raise_for_status()
        return str(r.json().get("state", "")).upper()

    def _post(self, lignes):
        r = self.session.post(f"{self.url}/api/v1/machine/sendGcode",
                              json={"commands": "\n".join(lignes)}, timeout=10)
        if r.status_code >= 400:
            raise ErreurMachine(f"UGS a refusé les commandes (HTTP "
                                f"{r.status_code}) : {r.text[:200]}")

    def _attendre_idle(self, delai_min, timeout):
        time.sleep(delai_min)
        fin = time.time() + timeout
        idle_consecutifs = 0
        while time.time() < fin:
            etat = self._etat()
            if "ALARM" in etat:
                raise ErreurMachine("ALARME machine signalée par UGS !")
            if etat == "IDLE":
                idle_consecutifs += 1
                if idle_consecutifs >= 3:
                    return
            else:
                idle_consecutifs = 0
            time.sleep(0.2)
        raise ErreurMachine("Délai dépassé : la machine n'est pas revenue "
                            "à l'état IDLE.")

    def executer(self, lignes, titre, duree):
        lignes = nettoyer(lignes)
        print(f"[UGS] {titre} ({len(lignes)} lignes, ~{duree:.0f} s)")
        self._attendre_idle(0, 30)          # rien ne doit tourner avant
        if self.ligne_par_ligne:
            for l in lignes:
                self._post([l])
                m = re.match(r"G4\s*P([\d.]+)", l)
                self._attendre_idle(0.3 + (float(m.group(1)) if m else 0), 120)
        else:
            self._post(lignes)
            self._attendre_idle(0.5 + duree * 0.7, duree * 3 + 30)

    def arret_urgence(self):
        try:
            self.session.get(f"{self.url}/api/v1/machine/softReset", timeout=2)
            print("[UGS] Soft reset envoyé (arrêt machine + pompe).")
        except Exception:
            print("!!! Impossible d'envoyer l'arrêt : utilisez le bouton "
                  "Stop/Reset d'UGS !")

    def fermer(self):
        if self.session:
            self.session.close()


class EnvoiSerieGRBL:
    """Envoi direct au GRBL de la 3018 par USB (UGS doit être déconnecté)."""
    nom = "serie"

    def __init__(self, port=PORT_SERIE, vitesse=VITESSE_SERIE):
        self.port, self.vitesse = port, vitesse
        self.ser = None

    def connecter(self):
        try:
            import serial
        except ImportError:
            sys.exit("Module 'pyserial' manquant : pip install pyserial")
        try:
            self.ser = serial.Serial(self.port, self.vitesse, timeout=1)
        except Exception as e:
            raise ErreurMachine(f"Port {self.port} inaccessible ({e}).\n"
                                "  -> UGS est-il encore connecté au port ?")
        self.ser.write(b"\r\n\r\n")
        time.sleep(2)                      # GRBL redémarre à l'ouverture
        self.ser.reset_input_buffer()
        etat = self._etat()
        print(f"[SÉRIE] Connecté à {self.port} - état GRBL : {etat}")
        if etat.startswith("Alarm"):
            rep = input("GRBL est en ALARME. Envoyer $X pour déverrouiller ? "
                        "(o/n) ").strip().lower()
            if rep != "o":
                raise ErreurMachine("Machine en alarme, arrêt.")
            self._ligne("$X")

    def _ligne(self, ligne, timeout=180):
        self.ser.write((ligne + "\n").encode("ascii"))
        fin = time.time() + timeout
        while time.time() < fin:
            rep = self.ser.readline().decode("ascii", errors="ignore").strip()
            if not rep:
                continue
            if rep == "ok":
                return
            if rep.startswith("error") or rep.startswith("ALARM"):
                raise ErreurMachine(f"GRBL : '{rep}' sur la ligne '{ligne}'")
        raise ErreurMachine(f"Pas de réponse de GRBL pour '{ligne}'")

    def _etat(self):
        self.ser.write(b"?")
        fin = time.time() + 2
        while time.time() < fin:
            rep = self.ser.readline().decode("ascii", errors="ignore").strip()
            if rep.startswith("<"):
                return rep[1:].split("|")[0].split(",")[0]
        return "Inconnu"

    def executer(self, lignes, titre, duree):
        lignes = nettoyer(lignes)
        print(f"[SÉRIE] {titre} ({len(lignes)} lignes, ~{duree:.0f} s)")
        for l in lignes:
            self._ligne(l)
        fin = time.time() + duree * 3 + 30
        while time.time() < fin:
            etat = self._etat()
            if etat.startswith("Alarm"):
                raise ErreurMachine("ALARME GRBL !")
            if etat == "Idle":
                return
            time.sleep(0.2)
        raise ErreurMachine("Délai dépassé : la machine n'est pas revenue "
                            "à l'état Idle.")

    def arret_urgence(self):
        if self.ser:
            self.ser.write(b"\x18")        # Ctrl-X = soft reset GRBL
            print("[SÉRIE] Soft reset envoyé (arrêt machine + pompe).")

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
        self.nouvelle_partie()

    def parking(self):
        lignes, d = self.gen.aller_a(POSITION_PARKING, Z_SECURITE, "Parking")
        self.envoi.executer(lignes, "Parking", d)


# =============================================================================
#  VÉRIFICATIONS, CALIBRATION, TESTS
# =============================================================================

def verifier_configuration(mode, calibration=False):
    erreurs = []
    positions = [(f"case {k}", v) for k, v in CASES.items()]
    positions += [(f"réserve humain {i + 1}", p) for i, p in enumerate(RESERVE_HUMAIN)]
    positions += [(f"réserve robot {i + 1}", p) for i, p in enumerate(RESERVE_ROBOT)]
    positions += [("parking", POSITION_PARKING)]

    if sorted(CASES) != list(range(1, 10)):
        erreurs.append("CASES doit contenir exactement les cases 1 à 9.")
    for nom, p in positions:
        try:
            x, y = float(p[0]), float(p[1])
        except (TypeError, ValueError, IndexError):
            erreurs.append(f"Position invalide pour {nom} : {p}")
            continue
        if not (LIMITE_X[0] <= x <= LIMITE_X[1] and LIMITE_Y[0] <= y <= LIMITE_Y[1]):
            erreurs.append(f"{nom} ({x}, {y}) est hors des limites "
                           f"X{LIMITE_X} Y{LIMITE_Y}.")
    if len(RESERVE_HUMAIN) < 5 or len(RESERVE_ROBOT) < 5:
        erreurs.append("Il faut au moins 5 emplacements par réserve.")
    if Z_SECURITE <= max(Z_RESERVE, Z_CASE) + 2:
        erreurs.append("Z_SECURITE doit être au moins 2 mm au-dessus de "
                       "Z_RESERVE et Z_CASE.")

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
        rep = input(f"  {nom} : X={pos[0]}  Y={pos[1]}  -> OK ? ").strip().lower()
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
