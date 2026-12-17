#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
===============================================================================
  MORPION CNC - INTERFACE GRAPHIQUE  (Vevor 3018 + ventouse, pilotée via UGS)
===============================================================================

Lancement :   python morpion_cnc_gui.py

Ce fichier doit être dans le MÊME DOSSIER que morpion_cnc.py, qui contient le
moteur (IA, G-code, envoi à la machine) et la PARTIE À COMPLÉTER (positions du
socle de jeu). Tkinter est fourni avec Python : rien de plus à installer
(sauf 'requests' pour le mode UGS et 'pyserial' pour le mode série).

Fenêtre principale : plateau cliquable, connexion, partie, arrêt d'urgence,
journal.
Menu Debug (Ctrl+D) : état machine, déplacements manuels (jog), pompe,
point zéro du socle (les positions suivent quand on refait le zéro),
calibration des positions (avec enregistrement dans morpion_cnc.py), console
G-code, analyse de l'IA, mode démo robot contre robot, pas à pas, réglages.

Raccourcis : 1-9 jouer une case | Ctrl+N nouvelle partie | Ctrl+D debug |
             Échap ARRÊT D'URGENCE
===============================================================================
"""

import os
import queue
import random
import re
import shutil
import threading
import time
import traceback
import tkinter as tk
from datetime import datetime
from tkinter import ttk, messagebox, filedialog, scrolledtext

import morpion_cnc as m

BLEU = "#1f6feb"
ROUGE = "#cf222e"
VERT = "#1a7f37"
ORANGE = "#bc4c00"
GRIS = "#8c959f"
GRIS_CLAIR = "#d0d7de"
FOND_PLATEAU = "#fbfaf7"
TAILLE_PLATEAU = 420
X, O = m.SYMBOLE_HUMAIN, m.SYMBOLE_ROBOT


def lister_ports():
    try:
        from serial.tools import list_ports
        return [p.device for p in list_ports.comports()]
    except Exception:
        return []


def valeurs_parametre(mode):
    """Valeurs proposées pour le champ 'Adresse / port' selon le mode."""
    return {
        "ugs": [m.UGS_URL],
        "serie": lister_ports() or [m.PORT_SERIE],
        "fichier": [m.DOSSIER_FICHIERS],
        "simulation": [""],
    }[mode]


# =============================================================================
#  Enveloppe Debug autour du mode d'envoi
# =============================================================================

class EnvoiDebug:
    """Se place entre le jeu et le vrai mode d'envoi : mémorise le dernier
    G-code, demande confirmation en mode pas à pas, suit l'état de la pompe."""

    def __init__(self, interne, app):
        self.interne = interne
        self.app = app
        self.dernier = []
        self.dernier_titre = ""

    def __getattr__(self, nom):                 # tout le reste -> interne
        return getattr(self.interne, nom)

    def executer(self, lignes, titre, duree):
        self.dernier, self.dernier_titre = list(lignes), titre
        self.app.ui(self.app.maj_dernier_gcode)
        if self.app.opts["confirmer"]:
            ok = self.app.demander(lambda: self.app.dialogue_pas_a_pas(titre, lignes))
            if not ok:
                raise m.ErreurMachine(f"Envoi annulé (pas à pas) : {titre}")
        if self.app.opts["gcode_journal"] and self.interne.nom != "simulation":
            for l in lignes:
                self.interne.journal("   " + l)
        self.interne.executer(lignes, titre, duree)
        self._suivre_pompe(lignes)

    def envoyer_brut(self, ligne):
        reponse = self.interne.envoyer_brut(ligne)
        self._suivre_pompe([ligne])
        return reponse

    def arret_urgence(self):
        self.interne.arret_urgence()
        self.app.ui(self.app.maj_pompe, False)

    def _suivre_pompe(self, lignes):
        for l in m.nettoyer(lignes):
            u = l.upper()
            if re.match(r"M0?[34](\D|$)", u):
                self.app.ui(self.app.maj_pompe, True)
            elif re.match(r"M0?5(\D|$)", u):
                self.app.ui(self.app.maj_pompe, False)


# =============================================================================
#  Application principale
# =============================================================================

class Application:
    def __init__(self, root):
        self.root = root
        self.root.title("Morpion CNC - Vevor 3018")
        self.root.minsize(1000, 680)

        # File des actions machine (exécutées une par une dans un thread)
        self.taches = queue.Queue()
        self.ui_q = queue.Queue()
        self.verrou = threading.Lock()
        self.occupe = False

        # Machine et jeu
        self.envoi = None
        self.robot = m.RobotMorpion(None)
        self.plateau = m.Plateau()
        self.ia_robot = m.IARobot(O, X, m.NIVEAU_IA)
        self.partie_en_cours = False
        self.tour_humain = True
        self.coup_en_attente = None      # (case, symbole) pendant le mouvement
        self.en_erreur = False
        self.ligne_gagnante = None
        self.suggestion = None
        self.score = {"humain": 0, "robot": 0, "nul": 0}
        self.nb_parties_demo = 0
        self.dernier_etat = None
        self.pompe_active = False
        self.fen_debug = None

        # Options (lues aussi depuis le thread machine -> dict simple)
        self.opts = {"confirmer": False, "gcode_journal": False,
                     "scores_ia": False, "demo": False, "demo_boucle": False}
        self.var_confirmer = self._var_option("confirmer")
        self.var_gcode = self._var_option("gcode_journal")
        self.var_scores = self._var_option("scores_ia", redessiner=True)
        self.var_demo = self._var_option("demo")
        self.var_boucle = self._var_option("demo_boucle")
        self.var_ranger_auto = tk.BooleanVar(value=False)
        self.var_pose_humain = tk.BooleanVar(value=m.ROBOT_POSE_PIECES_HUMAIN)
        self.var_pose_humain.trace_add("write", lambda *a: setattr(
            m, "ROBOT_POSE_PIECES_HUMAIN", self.var_pose_humain.get()))
        self.var_auto_zero = tk.BooleanVar(value=True)
        self.wco_reference = None        # zéro de travail vu à la connexion
        self.var_facteur_sim = tk.DoubleVar(value=0.15)
        self.var_facteur_sim.trace_add("write", lambda *a: self._maj_facteur_sim())

        self._construire()
        self.dessiner()
        self.maj_bandeau()

        threading.Thread(target=self._boucle_travail, daemon=True).start()
        threading.Thread(target=self._boucle_etat, daemon=True).start()
        self.root.after(50, self._traiter_ui)
        self.root.protocol("WM_DELETE_WINDOW", self.quitter)
        self.log("Bienvenue ! Choisissez un mode, cliquez sur « Connecter », "
                 "puis « Nouvelle partie ». (Le mode simulation ne demande "
                 "aucune machine.)")

    def _var_option(self, cle, redessiner=False):
        v = tk.BooleanVar(value=self.opts[cle])

        def maj(*_):
            self.opts[cle] = v.get()
            if redessiner:
                self.dessiner()
        v.trace_add("write", maj)
        return v

    # -------------------------------------------------------------------------
    #  Construction de la fenêtre
    # -------------------------------------------------------------------------
    def _construire(self):
        style = ttk.Style()
        if "clam" in style.theme_names():
            style.theme_use("clam")
        style.configure("Statut.TLabel", font=("Helvetica", 15, "bold"))
        style.configure("Gros.TButton", font=("Helvetica", 11, "bold"), padding=6)

        self._construire_menu()

        self.bandeau = tk.Label(self.root, bg="#fff1e5", fg=ORANGE,
                                font=("Helvetica", 10, "bold"), anchor="w", padx=10)

        principal = ttk.Frame(self.root, padding=8)
        principal.pack(fill="both", expand=True)
        self.principal = principal
        principal.columnconfigure(1, weight=1)
        principal.rowconfigure(1, weight=1)

        # --- Plateau -----------------------------------------------------------
        cadre_plateau = ttk.LabelFrame(principal, text="Plateau", padding=6)
        cadre_plateau.grid(row=0, column=0, sticky="n", padx=(0, 8))
        self.canvas = tk.Canvas(cadre_plateau, width=TAILLE_PLATEAU,
                                height=TAILLE_PLATEAU, bg=FOND_PLATEAU,
                                highlightthickness=0, cursor="hand2")
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self._clic_plateau)
        self.canvas.bind("<Motion>", self._survol_plateau)
        self.canvas.bind("<Leave>", lambda e: self.canvas.delete("survol"))
        self.lbl_statut = ttk.Label(cadre_plateau, text="", style="Statut.TLabel",
                                    anchor="center", width=34)
        self.lbl_statut.pack(pady=(8, 2), fill="x")
        self.lbl_score = ttk.Label(cadre_plateau, anchor="center")
        self.lbl_score.pack(fill="x")
        self._maj_score()

        # --- Panneau de droite -------------------------------------------------
        droite = ttk.Frame(principal)
        droite.grid(row=0, column=1, sticky="nsew")
        droite.columnconfigure(0, weight=1)

        # Connexion
        cx = ttk.LabelFrame(droite, text="Connexion machine", padding=8)
        cx.grid(row=0, column=0, sticky="ew")
        cx.columnconfigure(1, weight=1)
        ttk.Label(cx, text="Mode :").grid(row=0, column=0, sticky="w")
        self.var_mode = tk.StringVar(value=m.MODE_ENVOI)
        cb = ttk.Combobox(cx, textvariable=self.var_mode, state="readonly",
                          values=["ugs", "serie", "fichier", "simulation"], width=12)
        cb.grid(row=0, column=1, sticky="w", padx=4)
        cb.bind("<<ComboboxSelected>>", lambda e: self._maj_parametre())
        ttk.Label(cx, text="Adresse / port :").grid(row=1, column=0, sticky="w", pady=4)
        self.var_param = tk.StringVar()
        self.cb_param = ttk.Combobox(cx, textvariable=self.var_param, width=28)
        self.cb_param.grid(row=1, column=1, sticky="ew", padx=4)
        self._maj_parametre()
        bt = ttk.Frame(cx)
        bt.grid(row=2, column=0, columnspan=2, sticky="w", pady=(4, 0))
        ttk.Button(bt, text="Connecter", command=self.connecter).pack(side="left")
        ttk.Button(bt, text="Déconnecter", command=self.deconnecter).pack(side="left", padx=4)
        self.lbl_connexion = tk.Label(cx, text="● Déconnecté", fg=GRIS,
                                      font=("Helvetica", 10, "bold"), anchor="w")
        self.lbl_connexion.grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))
        self.lbl_position = ttk.Label(cx, text="Position : -", font=("Courier", 10),
                                      justify="left")
        self.lbl_position.grid(row=4, column=0, columnspan=2, sticky="w")
        self.lbl_pompe = tk.Label(cx, text="Pompe : OFF", fg=GRIS, anchor="w")
        self.lbl_pompe.grid(row=5, column=0, columnspan=2, sticky="w")

        # Partie
        pt = ttk.LabelFrame(droite, text="Partie", padding=8)
        pt.grid(row=1, column=0, sticky="ew", pady=8)
        ttk.Label(pt, text="Qui commence :").grid(row=0, column=0, sticky="w")
        self.var_premier = tk.StringVar(value="humain")
        f = ttk.Frame(pt)
        f.grid(row=0, column=1, sticky="w")
        for t, v in (("Moi", "humain"), ("Le robot", "robot"), ("Au hasard", "hasard")):
            ttk.Radiobutton(f, text=t, value=v, variable=self.var_premier).pack(side="left", padx=2)
        ttk.Label(pt, text="Niveau du robot :").grid(row=1, column=0, sticky="w", pady=4)
        self.var_niveau = tk.StringVar(value=m.NIVEAU_IA)
        cbn = ttk.Combobox(pt, textvariable=self.var_niveau, state="readonly",
                           values=["facile", "moyen", "difficile"], width=12)
        cbn.grid(row=1, column=1, sticky="w")
        cbn.bind("<<ComboboxSelected>>", lambda e: setattr(
            self.ia_robot, "niveau", self.var_niveau.get()))
        ttk.Checkbutton(pt, text="La machine pose aussi mes pièces",
                        variable=self.var_pose_humain).grid(row=2, column=0, columnspan=2, sticky="w")
        ttk.Checkbutton(pt, text="Ranger les pièces automatiquement en fin de partie",
                        variable=self.var_ranger_auto).grid(row=3, column=0, columnspan=2, sticky="w")
        bp = ttk.Frame(pt)
        bp.grid(row=4, column=0, columnspan=2, sticky="w", pady=(6, 0))
        ttk.Button(bp, text="Nouvelle partie", style="Gros.TButton",
                   command=self.nouvelle_partie).pack(side="left")
        self.btn_reprendre = ttk.Button(bp, text="Reprendre", command=self.reprendre,
                                        state="disabled")
        self.btn_reprendre.pack(side="left", padx=4)
        ttk.Button(bp, text="Ranger le plateau", command=self.ranger_plateau).pack(side="left")

        # Arrêt d'urgence
        au = ttk.Frame(droite)
        au.grid(row=2, column=0, sticky="ew")
        au.columnconfigure(0, weight=1)
        tk.Button(au, text="ARRÊT D'URGENCE  (Échap)", bg=ROUGE, fg="white",
                  activebackground="#a40e26", activeforeground="white",
                  font=("Helvetica", 14, "bold"), relief="raised", bd=3,
                  command=self.arret_urgence).grid(row=0, column=0, sticky="ew", ipady=8)
        self.btn_rearmer = ttk.Button(au, text="Réarmer", command=self.rearmer,
                                      state="disabled")
        self.btn_rearmer.grid(row=0, column=1, sticky="ns", padx=(6, 0))

        ttk.Button(droite, text="Ouvrir le panneau Debug  (Ctrl+D)",
                   command=self.ouvrir_debug).grid(row=3, column=0, sticky="ew", pady=(8, 0))

        # --- Journal -------------------------------------------------------------
        jr = ttk.LabelFrame(principal, text="Journal", padding=4)
        jr.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        jr.columnconfigure(0, weight=1)
        jr.rowconfigure(0, weight=1)
        self.journal = scrolledtext.ScrolledText(jr, height=9, font=("Courier", 9),
                                                 state="disabled", wrap="word")
        self.journal.grid(row=0, column=0, sticky="nsew")
        self.journal.tag_configure("erreur", foreground=ROUGE)
        self.journal.tag_configure("gcode", foreground="#57606a")
        self.journal.tag_configure("ok", foreground=VERT)
        bj = ttk.Frame(jr)
        bj.grid(row=0, column=1, sticky="n", padx=4)
        ttk.Button(bj, text="Effacer", command=self.effacer_journal).pack(fill="x")
        ttk.Button(bj, text="Enregistrer…", command=self.enregistrer_journal).pack(fill="x", pady=4)

        # --- Barre d'état --------------------------------------------------------
        self.lbl_barre = ttk.Label(self.root, anchor="w", relief="sunken", padding=(6, 2))
        self.lbl_barre.pack(side="bottom", fill="x")

        # Raccourcis
        self.root.bind("<Escape>", lambda e: self.arret_urgence())
        self.root.bind("<Control-d>", lambda e: self.ouvrir_debug())
        self.root.bind("<Control-n>", lambda e: self.nouvelle_partie())
        for k in range(1, 10):
            self.root.bind(str(k), lambda e, k=k: self._touche_case(e, k))
            self.root.bind(f"<KP_{k}>", lambda e, k=k: self._touche_case(e, k))

    def _construire_menu(self):
        mb = tk.Menu(self.root)
        mf = tk.Menu(mb, tearoff=0)
        mf.add_command(label="Enregistrer le journal…", command=self.enregistrer_journal)
        mf.add_separator()
        mf.add_command(label="Quitter", command=self.quitter)
        mb.add_cascade(label="Fichier", menu=mf)

        mm = tk.Menu(mb, tearoff=0)
        mm.add_command(label="Connecter", command=self.connecter)
        mm.add_command(label="Déconnecter", command=self.deconnecter)
        mm.add_separator()
        mm.add_command(label="Initialiser (G21 G90, pompe OFF, Z sécurité)",
                       command=lambda: self.executer_gcode("Initialisation", self.robot.gen.entete))
        mm.add_command(label="Aller au parking", command=self.parking)
        mm.add_command(label="Ranger le plateau", command=self.ranger_plateau)
        mm.add_separator()
        mm.add_command(label="Déverrouiller ($X)", command=lambda: self.console("$X"))
        mm.add_command(label="ARRÊT D'URGENCE", accelerator="Échap",
                       command=self.arret_urgence)
        mb.add_cascade(label="Machine", menu=mm)

        md = tk.Menu(mb, tearoff=0)
        md.add_command(label="Ouvrir le panneau Debug", accelerator="Ctrl+D",
                       command=self.ouvrir_debug)
        md.add_separator()
        md.add_checkbutton(label="Pas à pas : confirmer chaque envoi de G-code",
                           variable=self.var_confirmer)
        md.add_checkbutton(label="Afficher le G-code dans le journal",
                           variable=self.var_gcode)
        md.add_checkbutton(label="Afficher les scores de l'IA sur le plateau",
                           variable=self.var_scores)
        md.add_checkbutton(label="Mode démo : robot contre robot", variable=self.var_demo)
        md.add_separator()
        md.add_checkbutton(label="Adapter les positions quand le zéro est refait",
                           variable=self.var_auto_zero)
        md.add_separator()
        md.add_command(label="Vérifier la configuration", command=self.verifier_config)
        md.add_command(label="Remettre le jeu à zéro (sans bouger la machine)",
                       command=self.remise_a_zero_logique)
        mb.add_cascade(label="Debug", menu=md)

        ma = tk.Menu(mb, tearoff=0)
        ma.add_command(label="Mode d'emploi rapide", command=self.aide)
        mb.add_cascade(label="Aide", menu=ma)
        self.root.config(menu=mb)

    def _maj_parametre(self):
        mode = self.var_mode.get()
        vals = valeurs_parametre(mode)
        self.cb_param["values"] = vals
        self.var_param.set(vals[0])
        self.cb_param.configure(state="disabled" if mode == "simulation" else "normal")

    # -------------------------------------------------------------------------
    #  Threads : file d'actions machine + interrogation de l'état
    # -------------------------------------------------------------------------
    def ui(self, fn, *args):
        """Demande l'exécution de fn dans le thread de l'interface."""
        self.ui_q.put((fn, args))

    def _traiter_ui(self):
        try:
            while True:
                fn, args = self.ui_q.get_nowait()
                try:
                    fn(*args)
                except Exception:
                    self.log(traceback.format_exc(), "erreur")
        except queue.Empty:
            pass
        finally:
            self.root.after(50, self._traiter_ui)

    def demander(self, fn):
        """Depuis le thread machine : ouvre une fenêtre et attend la réponse."""
        if threading.current_thread() is threading.main_thread():
            return fn()
        evt, res = threading.Event(), {}

        def f():
            try:
                res["v"] = fn()
            finally:
                evt.set()
        self.ui(f)
        evt.wait()
        return res.get("v")

    def soumettre(self, fn, *args, titre="", apres=None, sur_erreur=None):
        self.taches.put((fn, args, titre, apres, sur_erreur))
        self._maj_barre()

    def _boucle_travail(self):
        while True:
            fn, args, titre, apres, sur_erreur = self.taches.get()
            self.occupe = True
            self.ui(self._maj_occupe)
            try:
                with self.verrou:
                    resultat = fn(*args)
                if apres:
                    self.ui(apres, resultat)
            except m.ErreurMachine as e:
                self.ui(self._erreur, titre, str(e), sur_erreur)
            except Exception as e:
                self.ui(self.log, traceback.format_exc(), "erreur")
                self.ui(self._erreur, titre, f"{type(e).__name__} : {e}", sur_erreur)
            finally:
                self.occupe = False
                self.ui(self._maj_occupe)

    def _boucle_etat(self):
        """Lit l'état de la machine toutes les secondes, quand elle est libre."""
        while True:
            time.sleep(1.0)
            envoi = self.envoi
            if envoi is None or self.occupe or not self.verrou.acquire(blocking=False):
                continue
            try:
                etat = envoi.lire_etat()
            except Exception:
                etat = None
            finally:
                self.verrou.release()
            self.ui(self.maj_etat, etat)

    def _erreur(self, titre, message, sur_erreur):
        self.log(f"*** ERREUR ({titre or 'action'}) : {message}", "erreur")
        if sur_erreur:
            sur_erreur()
        if not (self.envoi and self.envoi.abandon):
            messagebox.showerror("Erreur machine", f"{titre}\n\n{message}")

    def vider_taches(self):
        try:
            while True:
                self.taches.get_nowait()
        except queue.Empty:
            pass

    # -------------------------------------------------------------------------
    #  Connexion
    # -------------------------------------------------------------------------
    def connecter(self):
        if self.occupe:
            messagebox.showinfo("Occupé", "Attendez la fin de l'action en cours.")
            return
        if self.envoi:
            self.deconnecter()
        mode = self.var_mode.get()
        interne = m.creer_envoi(mode)
        param = self.var_param.get().strip()
        if mode == "ugs" and param:
            interne.url = param.rstrip("/")
        elif mode == "serie" and param:
            interne.port = param
        elif mode == "fichier" and param:
            interne.dossier = param
        elif mode == "simulation":
            interne.facteur_temps = self.var_facteur_sim.get()
        interne.journal = lambda msg: self.ui(self.log, msg)
        interne.confirmer = lambda q: self.demander(
            lambda: messagebox.askyesno("Machine", q))
        interne.attendre_utilisateur = lambda msg: self.demander(
            lambda: messagebox.showinfo("Mode fichier", msg))
        envoi = EnvoiDebug(interne, self)
        self.envoi = envoi
        self.wco_reference = None
        self.lbl_connexion.config(text="● Connexion…", fg=ORANGE)

        def tache():
            envoi.connecter()
            self.robot.envoi = envoi
            lignes, d = self.robot.gen.entete()
            envoi.executer(lignes, "Initialisation", d)

        def ok(_):
            self.log(f"Connecté en mode « {mode} ».", "ok")
            self.lbl_connexion.config(text=f"● Connecté ({mode})", fg=VERT)
            self.maj_bandeau()

        def echec():
            self.envoi = None
            self.lbl_connexion.config(text="● Déconnecté", fg=GRIS)
        self.soumettre(tache, titre="Connexion", apres=ok, sur_erreur=echec)

    def deconnecter(self):
        if not self.envoi:
            return
        envoi, self.envoi = self.envoi, None
        self.vider_taches()
        try:
            envoi.fermer()
        except Exception:
            pass
        self.robot.envoi = None
        self.lbl_connexion.config(text="● Déconnecté", fg=GRIS)
        self.lbl_position.config(text="Position : -")
        self.wco_reference = None
        self.log("Déconnecté.")
        self.maj_bandeau()

    def verifier_connecte(self):
        if self.envoi is None:
            messagebox.showwarning("Non connecté",
                                   "Connectez-vous d'abord (bouton « Connecter »).\n"
                                   "Le mode « simulation » ne demande aucune machine.")
            return False
        if self.envoi.abandon:
            messagebox.showwarning("Arrêt d'urgence actif",
                                   "Cliquez sur « Réarmer » avant de continuer.")
            return False
        return True

    def executer_gcode(self, titre, generateur, apres=None):
        """generateur() -> (lignes, durée) ; exécuté dans le thread machine."""
        if not self.verifier_connecte():
            return

        def tache():
            lignes, d = generateur()
            self.envoi.executer(lignes, titre, d)
        self.soumettre(tache, titre=titre, apres=apres)

    def console(self, ligne, apres=None):
        if not self.verifier_connecte():
            return
        self.soumettre(lambda: self.envoi.envoyer_brut(ligne), titre=f"Console {ligne}",
                       apres=apres or (lambda rep: self.log(f"> {ligne}  ->  {' | '.join(rep or [])}")))

    def parking(self):
        self.executer_gcode("Parking", lambda: self.robot.gen.aller_a(
            m.POSITION_PARKING, m.Z_SECURITE, "Parking"))

    # -------------------------------------------------------------------------
    #  Arrêt d'urgence
    # -------------------------------------------------------------------------
    def arret_urgence(self):
        self.vider_taches()
        self.log("!!! ARRÊT D'URGENCE !!!", "erreur")
        if self.envoi:
            threading.Thread(target=self.envoi.arret_urgence, daemon=True).start()
        if self.partie_en_cours:
            self.en_erreur = True
        self.coup_en_attente = None
        self.btn_rearmer.config(state="normal")
        self.btn_reprendre.config(state="normal" if self.partie_en_cours else "disabled")
        self.statut("ARRÊT D'URGENCE", ROUGE)
        self.dessiner()

    def rearmer(self):
        if not self.envoi:
            self.btn_rearmer.config(state="disabled")
            return
        self.envoi.rearmer()
        self.btn_rearmer.config(state="disabled")
        self.log("Réarmé.", "ok")
        if messagebox.askyesno(
                "Réarmer",
                "Après un arrêt pendant un mouvement, GRBL passe en ALARME.\n\n"
                "Vérifiez que rien ne gêne la machine.\n"
                "Envoyer $X (déverrouiller) puis réinitialiser (pompe OFF, "
                "remontée en Z sécurité) ?"):
            self.console("$X")
            self.executer_gcode("Initialisation", self.robot.gen.entete)
        self.statut("Réarmé - « Reprendre » pour continuer"
                    if self.partie_en_cours else "Prêt", ORANGE)

    # -------------------------------------------------------------------------
    #  Déroulement d'une partie
    # -------------------------------------------------------------------------
    def _pret_a_jouer(self):
        if not self.verifier_connecte():
            return False
        erreurs = m.erreurs_configuration()
        if erreurs:
            messagebox.showerror("Configuration", "\n".join(erreurs))
            return False
        if not m.POSITIONS_VALIDEES and self.envoi.nom != "simulation":
            messagebox.showwarning(
                "Positions non validées",
                "Les positions du socle ne sont pas encore validées.\n\n"
                "Ouvrez Debug → onglet « Positions » : vérifiez chaque case et "
                "chaque réserve, puis cochez « Positions validées ».")
            return False
        return True

    def nouvelle_partie(self):
        if self.occupe or not self.taches.empty():
            messagebox.showinfo("Occupé", "Attendez la fin de l'action en cours.")
            return
        if not self._pret_a_jouer():
            return
        if self.robot.origine:
            rep = messagebox.askyesnocancel(
                "Plateau non rangé",
                "Des pièces sont encore sur le plateau.\n\n"
                "Oui : la machine les range dans les réserves\n"
                "Non : je les ai déjà remises à la main\n"
                "Annuler : ne rien faire")
            if rep is None:
                return
            if rep:
                self.ranger_plateau(apres=lambda: self.nouvelle_partie())
                return
            self.robot.nouvelle_partie()

        self.plateau = m.Plateau()
        self.robot.nouvelle_partie()
        self.ia_robot.niveau = self.var_niveau.get()
        self.partie_en_cours = True
        self.en_erreur = False
        self.ligne_gagnante = None
        self.suggestion = None
        self.btn_reprendre.config(state="disabled")
        premier = self.var_premier.get()
        self.tour_humain = (premier == "humain") if premier != "hasard" else random.choice([True, False])
        self.log("=== Nouvelle partie - " + ("vous commencez" if self.tour_humain
                                             else "le robot commence") + " ===", "ok")
        self.dessiner()
        self.tour_suivant()

    def tour_suivant(self):
        if not self.partie_en_cours or self.en_erreur:
            return
        if self.plateau.termine():
            self.fin_partie()
            return
        if self.tour_humain and not self.opts["demo"]:
            self.statut(f"À vous de jouer ({X})", BLEU)
            self.maj_analyse()
            return
        symbole = X if self.tour_humain else O
        ia = self.ia_robot if symbole == O else m.IARobot(X, O, self.var_niveau.get())
        self.statut("Le robot réfléchit…", ROUGE if symbole == O else BLEU)
        self.root.update_idletasks()
        case = ia.choisir(self.plateau)
        self.lancer_coup(case, symbole)

    def _touche_case(self, event, case):
        if isinstance(event.widget, (tk.Entry, ttk.Entry, ttk.Combobox, tk.Text)):
            return
        self.jouer_humain(case)

    def _case_sous(self, x, y):
        c = TAILLE_PLATEAU / 3
        col, lig = int(x // c), int(y // c)
        if 0 <= col < 3 and 0 <= lig < 3:
            return lig * 3 + col + 1
        return None

    def _clic_plateau(self, e):
        case = self._case_sous(e.x, e.y)
        if case:
            self.jouer_humain(case)

    def _peut_jouer(self):
        return (self.partie_en_cours and self.tour_humain and not self.en_erreur
                and not self.opts["demo"] and self.coup_en_attente is None
                and not self.occupe and self.taches.empty())

    def jouer_humain(self, case):
        if not self._peut_jouer() or case not in self.plateau.libres():
            self.root.bell()
            return
        self.lancer_coup(case, X)

    def lancer_coup(self, case, symbole):
        self.coup_en_attente = (case, symbole)
        self.suggestion = None
        self.dessiner()
        qui = "Le robot" if symbole == O else ("Le robot (démo)" if self.opts["demo"] else "Vous")
        self.log(f"{qui} : {symbole} en case {case}")
        manuel = symbole == X and not m.ROBOT_POSE_PIECES_HUMAIN and not self.opts["demo"]
        if manuel:
            fn = self.robot.noter_pose_manuelle
        else:
            self.statut(f"La machine pose {symbole} en case {case}…", GRIS)
            fn = self.robot.poser
        self.soumettre(fn, symbole, case, titre=f"Pose {symbole} case {case}",
                       apres=lambda _: self.coup_termine(case, symbole),
                       sur_erreur=self.coup_echoue)

    def coup_termine(self, case, symbole):
        self.coup_en_attente = None
        self.plateau.jouer(case, symbole)
        self.tour_humain = symbole == O
        self.dessiner()
        self.maj_analyse()
        self.root.after(400 if self.opts["demo"] else 50, self.tour_suivant)

    def coup_echoue(self):
        self.coup_en_attente = None
        if self.partie_en_cours:
            self.en_erreur = True
            self.btn_reprendre.config(state="normal")
            self.statut("Erreur - vérifiez puis « Reprendre »", ROUGE)
        self.dessiner()

    def reprendre(self):
        if not self.partie_en_cours:
            return
        if self.envoi and self.envoi.abandon:
            messagebox.showinfo("Réarmer", "Cliquez d'abord sur « Réarmer ».")
            return
        if not messagebox.askyesno(
                "Reprendre",
                "Vérifiez le plateau : la dernière pièce a pu être lâchée en "
                "route ou rester sur la ventouse.\n\nLe plateau réel correspond-il "
                "à celui de l'écran ?\n(Sinon corrigez-le à la main d'abord.)"):
            return
        self.en_erreur = False
        self.btn_reprendre.config(state="disabled")
        self.tour_suivant()

    def fin_partie(self):
        self.partie_en_cours = False
        g = self.plateau.gagnant()
        if g:
            for ligne in m.LIGNES_GAGNANTES:
                if all(self.plateau.cases[c] == g for c in ligne):
                    self.ligne_gagnante = ligne
                    break
        demo = self.opts["demo"]
        if g == X:
            self.score["humain"] += 1
            self.statut("Robot X gagne (démo)" if demo else "Bravo, vous avez gagné !", BLEU)
        elif g == O:
            self.score["robot"] += 1
            self.statut("Le robot a gagné !", ROUGE)
        else:
            self.score["nul"] += 1
            self.statut("Match nul !", ORANGE)
        self.log(f"=== Fin de partie : {self.lbl_statut.cget('text')} ===", "ok")
        self._maj_score()
        self.dessiner()

        enchainer = demo and self.opts["demo_boucle"]
        if self.var_ranger_auto.get() or enchainer:
            if enchainer:
                self.nb_parties_demo += 1
                self.log(f"Démo en boucle : partie n°{self.nb_parties_demo} terminée.")
            self.ranger_plateau(apres=(lambda: self.root.after(1000, self._demo_suivante))
                                if enchainer else None)
        else:
            self.parking()

    def _demo_suivante(self):
        if self.opts["demo"] and self.opts["demo_boucle"] and not self.en_erreur:
            self.nouvelle_partie()

    def ranger_plateau(self, apres=None):
        if not self.verifier_connecte():
            return
        if self.partie_en_cours and not messagebox.askyesno(
                "Partie en cours", "Une partie est en cours. La terminer et ranger ?"):
            return
        self.partie_en_cours = False
        if not self.robot.origine:
            self.log("Rien à ranger.")
            if apres:
                apres()
            return

        def tache():
            self.robot.ranger_plateau()
            lignes, d = self.robot.gen.aller_a(m.POSITION_PARKING, m.Z_SECURITE, "Parking")
            self.envoi.executer(lignes, "Parking", d)

        def fini(_):
            self.plateau = m.Plateau()
            self.ligne_gagnante = None
            self.dessiner()
            self.log("Plateau rangé.", "ok")
            if apres:
                apres()
        self.statut("Rangement des pièces…", GRIS)
        self.soumettre(tache, titre="Rangement", apres=fini)

    def remise_a_zero_logique(self):
        if not messagebox.askyesno(
                "Remise à zéro",
                "Vider le plateau à l'écran et considérer les réserves comme "
                "pleines, SANS bouger la machine ?\n\n(À utiliser après avoir "
                "remis les pièces à la main.)"):
            return
        self.vider_taches()
        self.plateau = m.Plateau()
        self.robot.nouvelle_partie()
        self.partie_en_cours = False
        self.en_erreur = False
        self.coup_en_attente = None
        self.ligne_gagnante = None
        self.btn_reprendre.config(state="disabled")
        self.statut("Prêt", GRIS)
        self.dessiner()
        self.log("Jeu remis à zéro (sans mouvement machine).")

    # -------------------------------------------------------------------------
    #  Dessin du plateau
    # -------------------------------------------------------------------------
    def _centre(self, case):
        c = TAILLE_PLATEAU / 3
        lig, col = divmod(case - 1, 3)
        return col * c + c / 2, lig * c + c / 2

    def _symbole(self, case, symbole, couleur, pointille=False):
        cx, cy = self._centre(case)
        r = TAILLE_PLATEAU / 3 * 0.30
        tir = (6, 4) if pointille else None
        if symbole == X:
            self.canvas.create_line(cx - r, cy - r, cx + r, cy + r, width=10,
                                    fill=couleur, capstyle="round", dash=tir)
            self.canvas.create_line(cx - r, cy + r, cx + r, cy - r, width=10,
                                    fill=couleur, capstyle="round", dash=tir)
        else:
            self.canvas.create_oval(cx - r, cy - r, cx + r, cy + r, width=10,
                                    outline=couleur, dash=tir)

    def dessiner(self):
        cv = self.canvas
        cv.delete("all")
        c = TAILLE_PLATEAU / 3
        for i in (1, 2):
            cv.create_line(i * c, 12, i * c, TAILLE_PLATEAU - 12, width=4, fill="#444c56")
            cv.create_line(12, i * c, TAILLE_PLATEAU - 12, i * c, width=4, fill="#444c56")

        scores = {}
        if (self.opts["scores_ia"] and self.partie_en_cours and not self.plateau.termine()
                and self.coup_en_attente is None):
            trait = X if self.tour_humain else O
            scores = m.IARobot(trait, O if trait == X else X).scores(self.plateau)

        for case in range(1, 10):
            cx, cy = self._centre(case)
            cv.create_text(cx - c / 2 + 12, cy - c / 2 + 12, text=str(case),
                           fill=GRIS, font=("Helvetica", 10))
            s = self.plateau.cases[case]
            if s:
                self._symbole(case, s, BLEU if s == X else ROUGE)
            elif self.coup_en_attente and self.coup_en_attente[0] == case:
                self._symbole(case, self.coup_en_attente[1], GRIS_CLAIR, pointille=True)
            elif case == self.suggestion:
                cv.create_oval(cx - 18, cy - 18, cx + 18, cy + 18, outline=VERT, width=3)
                cv.create_text(cx, cy + 32, text="suggestion", fill=VERT, font=("Helvetica", 9))
            if case in scores and case != self.suggestion:
                v = scores[case]
                coul = VERT if v > 0 else (ROUGE if v < 0 else GRIS)
                cv.create_text(cx, cy, text=f"{v:+d}" if v else "0", fill=coul,
                               font=("Helvetica", 20, "bold"))
                cv.create_text(cx, cy + 24, text="score IA", fill=GRIS_CLAIR,
                               font=("Helvetica", 8))

        if self.ligne_gagnante:
            (x1, y1), (x2, y2) = self._centre(self.ligne_gagnante[0]), self._centre(self.ligne_gagnante[2])
            dx, dy = (x2 - x1) * 0.18, (y2 - y1) * 0.18
            cv.create_line(x1 - dx, y1 - dy, x2 + dx, y2 + dy, width=8, fill=VERT,
                           capstyle="round")

    def _survol_plateau(self, e):
        self.canvas.delete("survol")
        case = self._case_sous(e.x, e.y)
        if case and self._peut_jouer() and case in self.plateau.libres():
            c = TAILLE_PLATEAU / 3
            lig, col = divmod(case - 1, 3)
            self.canvas.create_rectangle(col * c + 6, lig * c + 6, col * c + c - 6,
                                         lig * c + c - 6, outline=BLEU, width=2,
                                         dash=(4, 3), tags="survol")

    # -------------------------------------------------------------------------
    #  Mises à jour de l'affichage
    # -------------------------------------------------------------------------
    def statut(self, texte, couleur="black"):
        self.lbl_statut.config(text=texte, foreground=couleur)

    def _maj_score(self):
        s = self.score
        self.lbl_score.config(text=f"Vous {s['humain']}  -  Robot {s['robot']}  -  Nuls {s['nul']}")

    def _maj_occupe(self):
        self.canvas.config(cursor="watch" if self.occupe else "hand2")
        self._maj_barre()

    def _maj_barre(self):
        mode = self.envoi.nom if self.envoi else "déconnecté"
        etat = "en mouvement…" if self.occupe else "libre"
        attente = self.taches.qsize()
        txt = f"Mode : {mode}   |   Machine : {etat}"
        if attente:
            txt += f"   |   {attente} action(s) en attente"
        if self.opts["confirmer"]:
            txt += "   |   PAS À PAS actif"
        self.lbl_barre.config(text=txt)

    def maj_etat(self, etat):
        self.dernier_etat = etat
        if self.envoi is None:
            return
        if etat is None:
            self.lbl_connexion.config(text=f"● {self.envoi.nom} : pas de réponse", fg=ORANGE)
        else:
            e = etat["etat"] or "?"
            coul = ROUGE if "ALARM" in e.upper() else (VERT if e.upper().startswith("IDLE") else BLEU)
            self.lbl_connexion.config(text=f"● Connecté ({self.envoi.nom}) - {e}", fg=coul)
            if etat["pos"]:
                x, y, z = etat["pos"]
                rx, ry, rz = (p - z0 for p, z0 in zip(etat["pos"], m.POINT_ZERO))
                self.lbl_position.config(
                    text=f"UGS        : X{x:8.2f}  Y{y:8.2f}  Z{z:7.2f}\n"
                         f"Rel. zéro  : X{rx:8.2f}  Y{ry:8.2f}  Z{rz:7.2f}")
            self._detecter_nouveau_zero(etat.get("wco"))
        if self.fen_debug:
            self.fen_debug.maj_etat(etat)
        self._maj_barre()

    # -------------------------------------------------------------------------
    #  Point zéro du socle
    # -------------------------------------------------------------------------
    def _detecter_nouveau_zero(self, wco):
        """Si le zéro de travail a été refait (dans UGS ou ailleurs), décale
        le point zéro pour que les positions restent au même endroit."""
        if wco is None:
            return
        if self.wco_reference is None:
            self.wco_reference = wco
            return
        if max(abs(a - b) for a, b in zip(wco, self.wco_reference)) <= 0.005:
            return
        delta = tuple(a - b for a, b in zip(self.wco_reference, wco))
        self.wco_reference = wco
        if not self.opts_auto_zero():
            self.log("Le zéro de travail a changé, mais l'adaptation automatique est "
                     "désactivée : les positions ne suivent PAS.", "erreur")
            return
        ancien = m.POINT_ZERO
        m.decaler_point_zero(delta)
        self.log(f"Nouveau zéro détecté -> point zéro du socle {ancien} -> {m.POINT_ZERO} "
                 "(positions adaptées)", "ok")
        self.positions_changees()
        messagebox.showinfo(
            "Nouveau zéro détecté",
            "Le zéro de travail vient d'être refait.\n\n"
            f"Point zéro du socle : {ancien}\n  ->  {m.POINT_ZERO}\n\n"
            "Les positions des cases et des réserves ont été adaptées.\n"
            "Pensez à « Enregistrer dans morpion_cnc.py » pour le garder.")

    def opts_auto_zero(self):
        return self.var_auto_zero.get()

    def faire_zero(self, axes):
        """Place le zéro de travail ici (G10 L20) et adapte les positions."""
        if not self.verifier_connecte():
            return
        envoi, gen = self.envoi, self.robot.gen

        def tache():
            e1 = envoi.lire_etat()
            lignes, _ = gen.faire_zero(axes)
            envoi.executer(lignes, f"Zéro {axes} ici", 0.5)
            return e1, envoi.lire_etat()

        def fini(res):
            e1, e2 = res
            if e1.get("wco") and e2.get("wco"):
                delta = tuple(a - b for a, b in zip(e1["wco"], e2["wco"]))
            elif e1.get("pos"):
                delta = tuple(-p if a in axes else 0.0 for a, p in zip("XYZ", e1["pos"]))
            else:
                messagebox.showwarning(
                    "Point zéro", "Position machine inconnue dans ce mode : le point zéro "
                    "n'a pas pu être adapté.\nUtilisez « Le repère est ici » dans "
                    "Debug → Point zéro.")
                return
            self.wco_reference = e2.get("wco")
            ancien = m.POINT_ZERO
            m.decaler_point_zero(delta)
            gen.synchroniser(e2.get("pos"))
            self.log(f"Zéro {axes} fait ici -> point zéro du socle {ancien} -> "
                     f"{m.POINT_ZERO} (positions adaptées)", "ok")
            self.positions_changees()
            self.maj_etat(e2)
        self.soumettre(tache, titre=f"Zéro {axes}", apres=fini)

    def positions_changees(self):
        if self.fen_debug:
            self.fen_debug.rafraichir_tout()

    def maj_pompe(self, active):
        self.pompe_active = active
        self.lbl_pompe.config(text="Pompe : ON" if active else "Pompe : OFF",
                              fg=VERT if active else GRIS)
        if self.fen_debug:
            self.fen_debug.maj_pompe(active)

    def maj_dernier_gcode(self):
        if self.fen_debug:
            self.fen_debug.maj_dernier_gcode()

    def maj_analyse(self):
        if self.fen_debug:
            self.fen_debug.maj_analyse()

    def maj_bandeau(self):
        if not m.POSITIONS_VALIDEES and not (self.envoi and self.envoi.nom == "simulation"):
            self.bandeau.config(text="⚠  Positions du socle NON VALIDÉES : jeu bloqué sur la "
                                     "machine réelle. Calibrez dans Debug → Positions.")
            if not self.bandeau.winfo_ismapped():
                self.bandeau.pack(side="top", fill="x", before=self.principal)
        else:
            self.bandeau.pack_forget()

    def _maj_facteur_sim(self):
        try:
            f = self.var_facteur_sim.get()
        except tk.TclError:
            return
        if self.envoi and self.envoi.nom == "simulation":
            self.envoi.interne.facteur_temps = f

    # -------------------------------------------------------------------------
    #  Journal
    # -------------------------------------------------------------------------
    def log(self, message, tag=None):
        if tag is None:
            if message.startswith("   ") or message.startswith("-----"):
                tag = "gcode"
            elif message.startswith("***") or "ERREUR" in message or "ALARME" in message:
                tag = "erreur"
        j = self.journal
        j.config(state="normal")
        j.insert("end", f"[{datetime.now():%H:%M:%S}] {message.rstrip()}\n", tag or ())
        if int(j.index("end-1c").split(".")[0]) > 3000:
            j.delete("1.0", "500.0")
        j.see("end")
        j.config(state="disabled")

    def effacer_journal(self):
        self.journal.config(state="normal")
        self.journal.delete("1.0", "end")
        self.journal.config(state="disabled")

    def enregistrer_journal(self):
        chemin = filedialog.asksaveasfilename(
            defaultextension=".txt", initialfile=f"journal_morpion_{datetime.now():%Y%m%d_%H%M}.txt",
            filetypes=[("Texte", "*.txt")])
        if chemin:
            with open(chemin, "w", encoding="utf-8") as f:
                f.write(self.journal.get("1.0", "end"))
            self.log(f"Journal enregistré : {chemin}", "ok")

    # -------------------------------------------------------------------------
    #  Fenêtres diverses
    # -------------------------------------------------------------------------
    def dialogue_pas_a_pas(self, titre, lignes):
        """Fenêtre de confirmation avant envoi (mode pas à pas)."""
        d = tk.Toplevel(self.root)
        d.title("Pas à pas - confirmer l'envoi")
        d.transient(self.root)
        d.grab_set()
        ttk.Label(d, text=titre, font=("Helvetica", 11, "bold"), padding=8).pack(anchor="w")
        t = scrolledtext.ScrolledText(d, width=50, height=min(18, len(lignes) + 1),
                                      font=("Courier", 10))
        t.insert("1.0", "\n".join(lignes))
        t.config(state="disabled")
        t.pack(padx=8, fill="both", expand=True)
        res = {"ok": False}
        b = ttk.Frame(d, padding=8)
        b.pack(fill="x")

        def choisir(ok):
            res["ok"] = ok
            d.destroy()
        ttk.Button(b, text="Envoyer", command=lambda: choisir(True)).pack(side="right")
        ttk.Button(b, text="Annuler", command=lambda: choisir(False)).pack(side="right", padx=6)
        d.bind("<Return>", lambda e: choisir(True))
        d.bind("<Escape>", lambda e: choisir(False))
        d.protocol("WM_DELETE_WINDOW", lambda: choisir(False))
        self.root.wait_window(d)
        return res["ok"]

    def verifier_config(self):
        erreurs = m.erreurs_configuration()
        if erreurs:
            messagebox.showerror("Configuration", "Problèmes trouvés :\n\n- " + "\n- ".join(erreurs))
        else:
            messagebox.showinfo("Configuration",
                                "Aucune erreur de configuration.\n\nPositions validées : "
                                + ("oui" if m.POSITIONS_VALIDEES else "NON"))

    def aide(self):
        messagebox.showinfo("Mode d'emploi rapide", (
            "1. Choisissez le mode d'envoi :\n"
            "   - ugs : UGS ouvert, connecté à la 3018, Pendant web démarré\n"
            "   - serie : UGS déconnecté, port USB de la 3018\n"
            "   - fichier : un .nc par coup à lancer dans UGS\n"
            "   - simulation : sans machine\n"
            "2. Connecter.\n"
            "3. Première fois : Debug → Positions, vérifiez chaque position,\n"
            "   enregistrez-les dans morpion_cnc.py, cochez « Positions validées ».\n"
            "4. Nouvelle partie, puis cliquez sur une case (ou touches 1-9).\n\n"
            "Échap = ARRÊT D'URGENCE (soft reset : arrêt des axes et de la pompe)."))

    def ouvrir_debug(self):
        if self.fen_debug and self.fen_debug.winfo_exists():
            self.fen_debug.deiconify()
            self.fen_debug.lift()
            return
        try:
            self.fen_debug = FenetreDebug(self)
        except Exception:
            self.log(traceback.format_exc(), "erreur")
            messagebox.showerror("Panneau Debug", "Le panneau Debug n'a pas pu s'ouvrir.\n"
                                 "Le détail de l'erreur est dans le journal.")

    def quitter(self):
        if self.occupe and not messagebox.askyesno(
                "Quitter", "La machine est en mouvement. Quitter quand même ?\n"
                           "(Un arrêt d'urgence sera envoyé.)"):
            return
        if self.envoi:
            if self.occupe:
                self.envoi.arret_urgence()
            try:
                self.envoi.fermer()
            except Exception:
                pass
        self.root.destroy()


# =============================================================================
#  Fenêtre Debug
# =============================================================================

class FenetreDebug(tk.Toplevel):
    def __init__(self, app):
        super().__init__(app.root)
        self.app = app
        self.title("Morpion CNC - Debug")
        self.geometry("860x640")
        self.protocol("WM_DELETE_WINDOW", self.fermer)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=6, pady=6)
        for titre, construire in (("Machine", self._onglet_machine),
                                  ("Point zéro", self._onglet_zero),
                                  ("Positions / calibration", self._onglet_positions),
                                  ("Réglages", self._onglet_reglages),
                                  ("Console G-code", self._onglet_console),
                                  ("IA / jeu", self._onglet_ia),
                                  ("Dernier G-code", self._onglet_gcode)):
            nb_avant = len(self.nb.tabs())
            try:
                construire()
            except Exception:
                detail = traceback.format_exc()
                app.log(f"*** Erreur dans l'onglet Debug « {titre} » :\n{detail}", "erreur")
                if len(self.nb.tabs()) > nb_avant:          # onglet à moitié construit
                    self.nb.forget(self.nb.tabs()[-1])
                cadre = ttk.Frame(self.nb, padding=12)
                self.nb.add(cadre, text=f"{titre} (erreur)")
                ttk.Label(cadre, text=f"Cet onglet n'a pas pu être construit :\n\n{detail}",
                          foreground=ROUGE, font=("Courier", 9), justify="left",
                          wraplength=800).pack(anchor="w")

        for touche, (dx, dy, dz) in {"<Left>": (-1, 0, 0), "<Right>": (1, 0, 0),
                                     "<Up>": (0, 1, 0), "<Down>": (0, -1, 0),
                                     "<Prior>": (0, 0, 1), "<Next>": (0, 0, -1)}.items():
            self.bind(touche, lambda e, d=(dx, dy, dz): self._jog_clavier(e, *d))
        self.bind("<Escape>", lambda e: self.app.arret_urgence())

        self.rafraichir_tout()
        if app.dernier_etat:
            self.maj_etat(app.dernier_etat)
        self.maj_pompe(app.pompe_active)
        self.maj_dernier_gcode()
        self.maj_analyse()

    def fermer(self):
        self.app.fen_debug = None
        self.destroy()

    # ------------------------------------------------------------------ Machine
    def _onglet_machine(self):
        f = ttk.Frame(self.nb, padding=10)
        self.nb.add(f, text="Machine")
        f.columnconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)

        et = ttk.LabelFrame(f, text="État", padding=8)
        et.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        self.lbl_etat = tk.Label(et, text="État : -", font=("Helvetica", 12, "bold"), anchor="w")
        self.lbl_etat.pack(fill="x")
        self.lbl_pos = tk.Label(et, text="X -\nY -\nZ -", font=("Courier", 16),
                                justify="left", anchor="w")
        self.lbl_pos.pack(fill="x", pady=6)
        self.lbl_pompe_dbg = tk.Label(et, text="Pompe : OFF", fg=GRIS,
                                      font=("Helvetica", 11, "bold"), anchor="w")
        self.lbl_pompe_dbg.pack(fill="x")
        ttk.Label(et, text="Position en repère de travail (indisponible en mode fichier).",
                  foreground=GRIS, wraplength=330).pack(anchor="w", pady=(6, 0))

        ac = ttk.LabelFrame(f, text="Actions", padding=8)
        ac.grid(row=0, column=1, sticky="nsew")
        a = self.app
        boutons = [
            ("Lire l'état maintenant", self.lire_etat),
            ("Initialiser (pompe OFF, Z sécurité)",
             lambda: a.executer_gcode("Initialisation", a.robot.gen.entete)),
            ("Aller au parking", a.parking),
            ("Aller au point zéro du socle (Z sécurité)",
             lambda: a.executer_gcode("Point zéro", lambda: a.robot.gen.aller_a((0, 0), m.Z_SECURITE))),
            ("Déverrouiller ($X)", lambda: a.console("$X")),
            ("Soft reset (= arrêt d'urgence)", a.arret_urgence),
        ]
        for t, cmd in boutons:
            ttk.Button(ac, text=t, command=cmd).pack(fill="x", pady=1)

        po = ttk.LabelFrame(f, text="Pompe / ventouse", padding=8)
        po.grid(row=1, column=0, sticky="nsew", padx=(0, 6), pady=8)
        ttk.Button(po, text="Pompe ON", command=lambda: a.executer_gcode(
            "Pompe ON", lambda: a.robot.gen.pompe(True))).pack(side="left")
        ttk.Button(po, text="Pompe OFF", command=lambda: a.executer_gcode(
            "Pompe OFF", lambda: a.robot.gen.pompe(False))).pack(side="left", padx=4)
        ttk.Button(po, text="Test 2 s", command=lambda: a.executer_gcode(
            "Test pompe", lambda: a.robot.gen.test_pompe(2.0))).pack(side="left")

        jg = ttk.LabelFrame(f, text="Jog  (flèches, PageUp / PageDown)", padding=8)
        jg.grid(row=1, column=1, rowspan=2, sticky="nsew", pady=8)
        ttk.Label(jg, text="Pas (mm) :").grid(row=0, column=0, sticky="w")
        self.var_pas = tk.DoubleVar(value=1.0)
        fp = ttk.Frame(jg)
        fp.grid(row=0, column=1, columnspan=4, sticky="w")
        for p in (0.1, 1, 5, 10, 50):
            ttk.Radiobutton(fp, text=str(p), value=p, variable=self.var_pas).pack(side="left")
        ttk.Label(jg, text="Vitesse (mm/min) :").grid(row=1, column=0, sticky="w", pady=4)
        self.var_f_jog = tk.IntVar(value=1000)
        ttk.Spinbox(jg, from_=50, to=3000, increment=50, textvariable=self.var_f_jog,
                    width=7).grid(row=1, column=1, sticky="w")
        pad = ttk.Frame(jg)
        pad.grid(row=2, column=0, columnspan=5, pady=6)
        B = lambda t, d, r, c: ttk.Button(pad, text=t, width=6,
                                          command=lambda: self.jog(*d)).grid(row=r, column=c, padx=2, pady=2)
        B("Y+", (0, 1, 0), 0, 1)
        B("X-", (-1, 0, 0), 1, 0)
        B("X+", (1, 0, 0), 1, 2)
        B("Y-", (0, -1, 0), 2, 1)
        ttk.Separator(pad, orient="vertical").grid(row=0, column=3, rowspan=3, sticky="ns", padx=10)
        B("Z+", (0, 0, 1), 0, 4)
        B("Z-", (0, 0, -1), 2, 4)
        ttk.Label(jg, text="Attention : le jog ne vérifie pas les limites.",
                  foreground=ORANGE).grid(row=3, column=0, columnspan=5, sticky="w")

    def _jog_clavier(self, event, dx, dy, dz):
        if self.nb.index("current") != 0:
            return
        if isinstance(event.widget, (tk.Entry, ttk.Entry, ttk.Spinbox, tk.Text)):
            return
        self.jog(dx, dy, dz)

    def jog(self, dx, dy, dz):
        a = self.app
        if a.occupe or not a.taches.empty():
            return                          # on n'empile pas les jogs
        if not a.verifier_connecte():
            return
        pas = self.var_pas.get()
        f = max(50, int(self.var_f_jog.get()))

        def tache():
            lignes, d = a.robot.gen.jog(dx * pas, dy * pas, dz * pas, f)
            a.envoi.executer(lignes, "Jog", d)
            etat = a.envoi.lire_etat()
            a.robot.gen.synchroniser(etat["pos"])
            return etat
        a.soumettre(tache, titre="Jog", apres=a.maj_etat)

    def lire_etat(self):
        a = self.app
        if a.verifier_connecte():
            a.soumettre(a.envoi.lire_etat, titre="Lecture état", apres=a.maj_etat)

    def maj_etat(self, etat):
        if etat is None:
            self.lbl_etat.config(text="État : pas de réponse", fg=ORANGE)
            return
        e = etat["etat"] or "?"
        coul = ROUGE if "ALARM" in e.upper() else (VERT if e.upper().startswith("IDLE") else BLEU)
        self.lbl_etat.config(text=f"État : {e}", fg=coul)
        w = etat.get("wco")
        self.lbl_wco.config(text="Décalage du zéro (WCO) : " + (
            "X {:.3f}  Y {:.3f}  Z {:.3f}".format(*w) if w else "indisponible dans ce mode"))
        if etat["pos"]:
            x, y, z = etat["pos"]
            self.lbl_pos.config(text=f"X {x:9.3f}\nY {y:9.3f}\nZ {z:9.3f}")

    def maj_pompe(self, active):
        self.lbl_pompe_dbg.config(text="Pompe : ON" if active else "Pompe : OFF",
                                  fg=VERT if active else GRIS)

    # ---------------------------------------------------------------- Positions
    def _cles_positions(self):
        cles = [(("case", k), f"Case {k}") for k in range(1, 10)]
        cles += [(("rh", i), f"Réserve humain {i + 1}") for i in range(len(m.RESERVE_HUMAIN))]
        cles += [(("rr", i), f"Réserve robot {i + 1}") for i in range(len(m.RESERVE_ROBOT))]
        cles.append((("park", 0), "Parking"))
        return cles

    @staticmethod
    def lire_pos(cle):
        t, i = cle
        return {"case": lambda: m.CASES[i], "rh": lambda: m.RESERVE_HUMAIN[i],
                "rr": lambda: m.RESERVE_ROBOT[i], "park": lambda: m.POSITION_PARKING}[t]()

    @staticmethod
    def ecrire_pos(cle, pos):
        t, i = cle
        pos = (round(float(pos[0]), 3), round(float(pos[1]), 3))
        if t == "case":
            m.CASES[i] = pos
        elif t == "rh":
            m.RESERVE_HUMAIN[i] = pos
        elif t == "rr":
            m.RESERVE_ROBOT[i] = pos
        else:
            m.POSITION_PARKING = pos

    @staticmethod
    def z_de(cle):
        return {"case": m.Z_CASE, "rh": m.Z_RESERVE, "rr": m.Z_RESERVE}.get(cle[0], m.Z_SECURITE)

    def rafraichir_tout(self):
        """Après un changement du point zéro."""
        if not hasattr(self, "lbl_pz") or not hasattr(self, "arbre"):
            return
        self.rafraichir_positions()
        for i, v in enumerate(self.vars_pz):
            v.set(f"{m.POINT_ZERO[i]:.3f}")
        for n, v in self.vars_z.items():
            v.set(str(getattr(m, n)))
        self.lbl_pz.config(text="Point zéro actuel : X {:.3f}   Y {:.3f}   Z {:.3f}".format(*m.POINT_ZERO))

    # --------------------------------------------------------------- Point zéro
    def _onglet_zero(self):
        f = ttk.Frame(self.nb, padding=10)
        self.nb.add(f, text="Point zéro")
        a = self.app

        pz = ttk.LabelFrame(f, text="Point zéro du socle  (coordonnées de travail UGS du repère)",
                            padding=8)
        pz.pack(fill="x")
        self.lbl_pz = ttk.Label(pz, font=("Courier", 12, "bold"))
        self.lbl_pz.grid(row=0, column=0, columnspan=8, sticky="w", pady=(0, 6))
        self.vars_pz = []
        for i, axe in enumerate("XYZ"):
            ttk.Label(pz, text=f"{axe} :").grid(row=1, column=i * 2, sticky="e", padx=(8, 2))
            v = tk.StringVar(value=f"{m.POINT_ZERO[i]:.3f}")
            self.vars_pz.append(v)
            ttk.Entry(pz, textvariable=v, width=10).grid(row=1, column=i * 2 + 1)
        ttk.Button(pz, text="Appliquer", command=self.appliquer_point_zero).grid(row=1, column=6, padx=10)
        self.var_suivre = tk.BooleanVar(value=True)
        ttk.Checkbutton(pz, text="Les positions suivent le point zéro (normal)",
                        variable=self.var_suivre).grid(row=2, column=0, columnspan=8, sticky="w", pady=(6, 0))
        ttk.Label(pz, text="Décochez seulement pour déplacer le repère SANS déplacer les cases "
                           "(ex. : choisir un nouveau repère après la calibration).",
                  foreground=GRIS, wraplength=760).grid(row=3, column=0, columnspan=8, sticky="w")
        bz = ttk.Frame(pz)
        bz.grid(row=4, column=0, columnspan=8, sticky="w", pady=(8, 0))
        ttk.Button(bz, text="Le repère est ici (X Y)", command=lambda: self.repere_ici("XY")).pack(side="left")
        ttk.Button(bz, text="Le repère est ici (Z)", command=lambda: self.repere_ici("Z")).pack(side="left", padx=4)
        ttk.Button(bz, text="Aller au point zéro", command=lambda: a.executer_gcode(
            "Point zéro", lambda: a.robot.gen.aller_a((0, 0), m.Z_SECURITE))).pack(side="left")

        zr = ttk.LabelFrame(f, text="Refaire le zéro de travail (G54) à la position actuelle", padding=8)
        zr.pack(fill="x", pady=8)
        for axes in ("XY", "Z", "XYZ"):
            ttk.Button(zr, text=f"Zéro {' '.join(axes)} ici",
                       command=lambda ax=axes: a.faire_zero(ax)).pack(side="left", padx=(0, 6))
        ttk.Label(zr, text="Envoie G10 L20 P1, puis adapte le point zéro :\nles cases restent au même endroit.",
                  foreground=GRIS).pack(side="left", padx=8)

        au = ttk.LabelFrame(f, text="Zéro refait dans UGS", padding=8)
        au.pack(fill="x")
        ttk.Checkbutton(au, text="Adapter automatiquement les positions quand le zéro est refait "
                                 "(pendant que l'interface est connectée)",
                        variable=a.var_auto_zero).pack(anchor="w")
        self.lbl_wco = ttk.Label(au, text="Décalage du zéro (WCO) : -", font=("Courier", 10))
        self.lbl_wco.pack(anchor="w", pady=(4, 0))

        ttk.Label(f, foreground=GRIS, wraplength=780, justify="left", text=(
            "Principe : les cases, les réserves et les hauteurs sont enregistrées PAR RAPPORT au "
            "point zéro du socle (un repère physique, par ex. une croix au centre de la case 5). "
            "Le G-code envoyé = point zéro + position relative.\n"
            "• Zéro fait avec les boutons ci-dessus, ou dans UGS pendant que l'interface est "
            "connectée : adaptation automatique.\n"
            "• Après avoir éteint la machine (la 3018 n'a pas de capteurs de fin de course, elle "
            "oublie sa position) : faites le zéro sur le repère, ou amenez la ventouse sur le "
            "repère et cliquez « Le repère est ici ».\n"
            "• « Enregistrer dans morpion_cnc.py » (onglet Positions) garde le point zéro pour "
            "la prochaine fois.")).pack(anchor="w", pady=(10, 0))

    def appliquer_point_zero(self):
        try:
            nouveau = [float(v.get().replace(",", ".")) for v in self.vars_pz]
        except ValueError:
            messagebox.showerror("Erreur", "Valeurs numériques attendues.", parent=self)
            return
        self._changer_point_zero(nouveau)

    def repere_ici(self, axes):
        a = self.app
        if not a.verifier_connecte():
            return

        def fini(etat):
            if not etat or not etat["pos"]:
                messagebox.showwarning("Position", "Position machine indisponible dans ce mode.",
                                       parent=self)
                return
            nouveau = [etat["pos"][i] if axe in axes else m.POINT_ZERO[i]
                       for i, axe in enumerate("XYZ")]
            self._changer_point_zero(nouveau)
        a.soumettre(a.envoi.lire_etat, titre="Lecture position", apres=fini)

    def _changer_point_zero(self, nouveau):
        ancien = m.POINT_ZERO
        garder = not self.var_suivre.get()
        m.changer_point_zero(nouveau, garder_place=garder)
        self.app.log(f"Point zéro du socle : {ancien} -> {m.POINT_ZERO} "
                     + ("(positions gardées à leur place)" if garder else "(les positions suivent)"), "ok")
        self.rafraichir_tout()
        if self.app.envoi:
            self.app.robot.gen.synchroniser(self.app.dernier_etat and self.app.dernier_etat.get("pos"))

    def _onglet_positions(self):
        f = ttk.Frame(self.nb, padding=10)
        self.nb.add(f, text="Positions / calibration")
        f.columnconfigure(0, weight=1)
        f.rowconfigure(0, weight=1)

        self.arbre = ttk.Treeview(f, columns=("x", "y", "ux", "uy"), show="tree headings",
                                  selectmode="browse", height=12)
        self.arbre.heading("#0", text="Position")
        for col, titre in (("x", "X rel."), ("y", "Y rel."), ("ux", "X UGS"), ("uy", "Y UGS")):
            self.arbre.heading(col, text=titre)
            self.arbre.column(col, width=72, anchor="e")
        self.arbre.column("#0", width=140)
        self.arbre.grid(row=0, column=0, sticky="nsew")
        self.arbre.bind("<Double-1>", lambda e: self.modifier_position())
        sb = ttk.Scrollbar(f, orient="vertical", command=self.arbre.yview)
        sb.grid(row=0, column=1, sticky="ns")
        self.arbre.configure(yscrollcommand=sb.set)
        self.rafraichir_positions()

        cmd = ttk.Frame(f, padding=(10, 0))
        cmd.grid(row=0, column=2, sticky="n")
        a = self.app
        ttk.Label(cmd, text="Position sélectionnée :", font=("Helvetica", 10, "bold")).pack(anchor="w")
        for t, c in (("Aller au-dessus (Z sécurité)", lambda: self.aller(False)),
                     ("Descendre près de la pièce (+3 mm)", lambda: self.aller(True)),
                     ("Remonter en Z sécurité", lambda: a.executer_gcode("Remontée", a.robot.gen.remonter)),
                     ("Suivant ▸ (visite guidée)", self.suivant),
                     ("Enregistrer la position ACTUELLE ici", self.capturer),
                     ("Modifier à la main…", self.modifier_position)):
            ttk.Button(cmd, text=t, command=c).pack(fill="x", pady=1)

        ttk.Separator(cmd).pack(fill="x", pady=8)
        ttk.Label(cmd, text="Test de prise / dépose :", font=("Helvetica", 10, "bold")).pack(anchor="w")
        ft = ttk.Frame(cmd)
        ft.pack(fill="x")
        ttk.Label(ft, text="Case :").pack(side="left")
        self.var_case_test = tk.IntVar(value=5)
        ttk.Spinbox(ft, from_=1, to=9, width=3, textvariable=self.var_case_test).pack(side="left", padx=4)
        ttk.Button(cmd, text="Réserve sélectionnée → case", command=lambda: self.test_transfert(True)).pack(fill="x", pady=1)
        ttk.Button(cmd, text="Case → réserve sélectionnée", command=lambda: self.test_transfert(False)).pack(fill="x", pady=1)

        bas = ttk.Frame(f)
        bas.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.var_valide = tk.BooleanVar(value=m.POSITIONS_VALIDEES)
        ttk.Checkbutton(bas, text="Positions validées", variable=self.var_valide,
                        command=self.basculer_validation).pack(side="left")
        ttk.Button(bas, text="Enregistrer dans morpion_cnc.py",
                   command=self.enregistrer_fichier).pack(side="right")
        ttk.Button(bas, text="Voir / copier le code Python",
                   command=self.voir_code).pack(side="right", padx=6)

        zf = ttk.LabelFrame(f, text="Hauteurs Z (mm, relatives au point zéro du socle)", padding=6)
        zf.grid(row=1, column=0, columnspan=3, sticky="ew", pady=(8, 0))
        self.vars_z = {}
        for i, (nom, aide) in enumerate((("Z_SECURITE", "déplacements"),
                                         ("Z_RESERVE", "prise en réserve"),
                                         ("Z_CASE", "dépose sur case"))):
            ttk.Label(zf, text=f"{nom} ({aide}) :").grid(row=i, column=0, sticky="e", padx=(8, 4), pady=1)
            v = tk.StringVar(value=str(getattr(m, nom)))
            self.vars_z[nom] = v
            ttk.Entry(zf, textvariable=v, width=8).grid(row=i, column=1)
            ttk.Button(zf, text="Lire le Z actuel",
                       command=lambda n=nom: self.capturer_z(n)).grid(row=i, column=2, padx=4)
        ttk.Button(zf, text="Appliquer les hauteurs", command=self.appliquer_z).grid(
            row=0, column=3, rowspan=3, padx=16)

    def rafraichir_positions(self):
        sel = self.arbre.selection()
        self.arbre.delete(*self.arbre.get_children())
        for cle, nom in self._cles_positions():
            x, y = self.lire_pos(cle)
            ux, uy = m.vers_ugs((x, y))
            self.arbre.insert("", "end", iid=f"{cle[0]}:{cle[1]}", text=nom,
                              values=(f"{x:.2f}", f"{y:.2f}", f"{ux:.2f}", f"{uy:.2f}"))
        if sel and self.arbre.exists(sel[0]):
            self.arbre.selection_set(sel[0])
            self.arbre.see(sel[0])

    def cle_selection(self, silencieux=False):
        sel = self.arbre.selection()
        if not sel:
            if not silencieux:
                messagebox.showinfo("Positions", "Sélectionnez d'abord une position.", parent=self)
            return None
        t, i = sel[0].split(":")
        return (t, int(i))

    def aller(self, descendre):
        cle = self.cle_selection()
        if not cle:
            return
        pos = self.lire_pos(cle)
        nom = self.arbre.item(f"{cle[0]}:{cle[1]}", "text")
        z = self.z_de(cle) + 3.0 if descendre else m.Z_SECURITE
        self.app.executer_gcode(f"Calibration {nom}", lambda: self.app.robot.gen.aller_a(pos, z, nom))

    def suivant(self):
        enfants = self.arbre.get_children()
        sel = self.arbre.selection()
        i = (enfants.index(sel[0]) + 1) if sel else 0
        if i >= len(enfants):
            messagebox.showinfo("Visite guidée", "Toutes les positions ont été visitées.", parent=self)
            return
        self.arbre.selection_set(enfants[i])
        self.arbre.see(enfants[i])
        self.aller(True)

    def capturer(self):
        cle = self.cle_selection()
        if not cle or not self.app.verifier_connecte():
            return

        def fini(etat):
            if not etat or not etat["pos"]:
                messagebox.showwarning("Position", "Position machine indisponible dans ce mode.",
                                       parent=self)
                return
            x, y = m.depuis_ugs(etat["pos"][:2])
            self.ecrire_pos(cle, (x, y))
            self.rafraichir_positions()
            self.app.log(f"Position {cle} enregistrée : X{x:.3f} Y{y:.3f} relatif au point "
                         "zéro (pensez à « Enregistrer dans morpion_cnc.py »)", "ok")
        self.app.soumettre(self.app.envoi.lire_etat, titre="Lecture position", apres=fini)

    def modifier_position(self):
        cle = self.cle_selection()
        if not cle:
            return
        x, y = m.vers_ugs(self.lire_pos(cle))
        d = tk.Toplevel(self)
        d.title("Modifier la position")
        d.transient(self)
        d.grab_set()
        vx, vy = tk.StringVar(value=str(x)), tk.StringVar(value=str(y))
        ttk.Label(d, text=self.arbre.item(f"{cle[0]}:{cle[1]}", "text"),
                  font=("Helvetica", 11, "bold")).grid(row=0, column=0, columnspan=2, pady=6, padx=8)
        for r, (t, v) in enumerate((("X UGS (mm) :", vx), ("Y UGS (mm) :", vy)), start=1):
            ttk.Label(d, text=t).grid(row=r, column=0, sticky="e", padx=8)
            ttk.Entry(d, textvariable=v, width=10).grid(row=r, column=1, padx=8, pady=2)

        def ok(*_):
            try:
                self.ecrire_pos(cle, m.depuis_ugs((float(vx.get().replace(",", ".")),
                                                   float(vy.get().replace(",", ".")))))
            except ValueError:
                messagebox.showerror("Erreur", "Valeurs numériques attendues.", parent=d)
                return
            d.destroy()
            self.rafraichir_positions()
        ttk.Label(d, text="Valeurs « Work » affichées par UGS.\nLe programme les convertit\n"
                          "par rapport au point zéro.", foreground=GRIS, justify="center").grid(
            row=3, column=0, columnspan=2, padx=8)
        ttk.Button(d, text="OK", command=ok).grid(row=4, column=0, columnspan=2, pady=8)
        d.bind("<Return>", ok)

    def test_transfert(self, vers_case):
        cle = self.cle_selection()
        if not cle:
            return
        if cle[0] not in ("rh", "rr"):
            messagebox.showinfo("Test", "Sélectionnez un emplacement de réserve.", parent=self)
            return
        try:
            case = int(self.var_case_test.get())
            assert 1 <= case <= 9
        except Exception:
            messagebox.showerror("Test", "Case de 1 à 9.", parent=self)
            return
        res, cs = self.lire_pos(cle), m.CASES[case]
        g = self.app.robot.gen
        if vers_case:
            self.app.executer_gcode(f"Test réserve → case {case}",
                                    lambda: g.prendre_poser(res, m.Z_RESERVE, cs, m.Z_CASE, "Test"))
        else:
            self.app.executer_gcode(f"Test case {case} → réserve",
                                    lambda: g.prendre_poser(cs, m.Z_CASE, res, m.Z_RESERVE, "Test"))

    def capturer_z(self, nom):
        if not self.app.verifier_connecte():
            return

        def fini(etat):
            if etat and etat["pos"]:
                self.vars_z[nom].set(f"{etat['pos'][2] - m.POINT_ZERO[2]:.3f}")
            else:
                messagebox.showwarning("Position", "Position machine indisponible.", parent=self)
        self.app.soumettre(self.app.envoi.lire_etat, titre="Lecture Z", apres=fini)

    def appliquer_z(self):
        try:
            valeurs = {n: float(v.get().replace(",", ".")) for n, v in self.vars_z.items()}
        except ValueError:
            messagebox.showerror("Erreur", "Valeurs numériques attendues.", parent=self)
            return
        if valeurs["Z_SECURITE"] <= max(valeurs["Z_RESERVE"], valeurs["Z_CASE"]) + 2:
            messagebox.showerror("Erreur", "Z_SECURITE doit dépasser Z_RESERVE et Z_CASE "
                                           "d'au moins 2 mm.", parent=self)
            return
        for n, v in valeurs.items():
            setattr(m, n, v)
        self.app.log(f"Hauteurs appliquées : {valeurs}", "ok")

    def basculer_validation(self):
        m.POSITIONS_VALIDEES = self.var_valide.get()
        self.app.maj_bandeau()
        self.app.log(f"Positions validées : {m.POSITIONS_VALIDEES} (pour cette session ; "
                     "« Enregistrer dans morpion_cnc.py » pour le garder)")

    def code_python(self):
        L = [f"POINT_ZERO = ({m.POINT_ZERO[0]:.3f}, {m.POINT_ZERO[1]:.3f}, {m.POINT_ZERO[2]:.3f})", "",
             "#            case : (X,     Y)", "CASES = {"]
        L += [f"    {k}: ({m.CASES[k][0]:.2f}, {m.CASES[k][1]:.2f})," for k in range(1, 10)]
        L.append("}")
        for nom in ("RESERVE_HUMAIN", "RESERVE_ROBOT"):
            L.append(f"\n{nom} = [")
            L += [f"    ({x:.2f}, {y:.2f})," for x, y in getattr(m, nom)]
            L.append("]")
        L.append("")
        for nom in ("Z_SECURITE", "Z_RESERVE", "Z_CASE"):
            L.append(f"{nom} = {getattr(m, nom)}")
        L.append(f"POSITION_PARKING = ({m.POSITION_PARKING[0]:.2f}, {m.POSITION_PARKING[1]:.2f})")
        L.append(f"POSITIONS_VALIDEES = {m.POSITIONS_VALIDEES}")
        return "\n".join(L)

    def voir_code(self):
        code = self.code_python()
        d = tk.Toplevel(self)
        d.title("Code Python des positions")
        t = scrolledtext.ScrolledText(d, width=60, height=30, font=("Courier", 10))
        t.insert("1.0", code)
        t.pack(fill="both", expand=True, padx=6, pady=6)

        def copier():
            self.clipboard_clear()
            self.clipboard_append(code)
            self.app.log("Code des positions copié dans le presse-papiers.", "ok")
        ttk.Button(d, text="Copier dans le presse-papiers", command=copier).pack(pady=(0, 6))

    def enregistrer_fichier(self):
        """Réécrit les valeurs dans la PARTIE À COMPLÉTER de morpion_cnc.py
        (et les réglages vitesses/tempos), avec copie de sauvegarde .bak."""
        chemin = os.path.abspath(m.__file__)
        if not messagebox.askyesno(
                "Enregistrer",
                f"Écrire les positions, hauteurs et réglages actuels dans :\n{chemin}\n\n"
                "Une copie de sauvegarde (.bak) sera faite.", parent=self):
            return
        with open(chemin, encoding="utf-8") as f:
            src = f.read()
        debut = src.find("PARTIE À COMPLÉTER : POSITIONS")
        fin = src.find("FIN DE LA PARTIE À COMPLÉTER")
        if debut < 0 or fin < 0:
            messagebox.showerror("Erreur", "Repères de la partie à compléter introuvables.", parent=self)
            return
        bloc = src[debut:fin]
        liste = lambda nom: f"{nom} = [\n" + "".join(
            f"    ({x:.2f}, {y:.2f}),\n" for x, y in getattr(m, nom)) + "]"
        cases = "CASES = {\n" + "".join(
            f"    {k}: ({m.CASES[k][0]:.2f}, {m.CASES[k][1]:.2f}),\n" for k in range(1, 10)) + "}"
        park = f"({m.POSITION_PARKING[0]:.2f}, {m.POSITION_PARKING[1]:.2f})"
        pz = f"({m.POINT_ZERO[0]:.3f}, {m.POINT_ZERO[1]:.3f}, {m.POINT_ZERO[2]:.3f})"
        remplacements = [               # (motif, nouveau texte après le groupe 1)
            (r"^(POINT_ZERO\s*=\s*)\([^)]*\)", pz),
            (r"^(CASES = )\{.*?^\}", cases[len("CASES = "):]),
            (r"^(RESERVE_HUMAIN = )\[.*?^\]", liste("RESERVE_HUMAIN")[len("RESERVE_HUMAIN = "):]),
            (r"^(RESERVE_ROBOT = )\[.*?^\]", liste("RESERVE_ROBOT")[len("RESERVE_ROBOT = "):]),
            (r"^(Z_SECURITE\s*=\s*)-?[\d.]+", str(m.Z_SECURITE)),
            (r"^(Z_RESERVE\s*=\s*)-?[\d.]+", str(m.Z_RESERVE)),
            (r"^(Z_CASE\s*=\s*)-?[\d.]+", str(m.Z_CASE)),
            (r"^(POSITION_PARKING\s*=\s*)\([^)]*\)", park),
            (r"^(POSITIONS_VALIDEES\s*=\s*)(True|False)", str(m.POSITIONS_VALIDEES)),
        ]
        if not re.search(r"^POINT_ZERO\s*=", bloc, flags=re.M):
            bloc = re.sub(r"^(CASES = \{)", lambda mo: f"POINT_ZERO = {pz}\n\n" + mo.group(1),
                          bloc, count=1, flags=re.M)
        for motif, texte in remplacements:
            bloc, n = re.subn(motif, lambda mo, t=texte: mo.group(1) + t,
                              bloc, count=1, flags=re.M | re.S)
            if n != 1:
                messagebox.showerror("Erreur", f"Impossible de trouver « {motif} » dans le fichier.\n"
                                               "Rien n'a été modifié.", parent=self)
                return
        reste = src[fin:]
        for nom in ("F_XY_VIDE", "F_XY_CHARGE", "F_Z", "TEMPO_ASPIRATION", "TEMPO_RELACHE"):
            reste = re.sub(rf"^({nom}\s*=\s*)[\d.]+", lambda mo, n=nom: mo.group(1) + str(getattr(m, n)),
                           reste, count=1, flags=re.M)
        for nom in ("POMPE_ON", "POMPE_OFF"):
            reste = re.sub(rf"^({nom}\s*=\s*)\[[^\]\n]*\]", lambda mo, n=nom: mo.group(1) + repr(getattr(m, n)),
                           reste, count=1, flags=re.M)
        shutil.copyfile(chemin, chemin + ".bak")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write(src[:debut] + bloc + reste)
        self.app.log(f"Configuration enregistrée dans {chemin} (sauvegarde : .bak)", "ok")
        messagebox.showinfo("Enregistré", "Configuration enregistrée.", parent=self)

    # ----------------------------------------------------------------- Réglages
    def _onglet_reglages(self):
        f = ttk.Frame(self.nb, padding=10)
        self.nb.add(f, text="Réglages")
        rg = ttk.LabelFrame(f, text="Vitesses, temporisations et pompe (session en cours)", padding=8)
        rg.pack(fill="x")
        self.vars_reg = {}
        champs = [("F_XY_VIDE", "Vitesse XY à vide (mm/min)"),
                  ("F_XY_CHARGE", "Vitesse XY avec pièce (mm/min)"),
                  ("F_Z", "Vitesse Z (mm/min)"),
                  ("TEMPO_ASPIRATION", "Attente après pompe ON (s)"),
                  ("TEMPO_RELACHE", "Attente après pompe OFF (s)"),
                  ("POMPE_ON", "G-code pompe ON (séparés par ;)"),
                  ("POMPE_OFF", "G-code pompe OFF (séparés par ;)")]
        for r, (nom, txt) in enumerate(champs):
            val = getattr(m, nom)
            ttk.Label(rg, text=txt).grid(row=r, column=0, sticky="w", pady=2)
            v = tk.StringVar(value="; ".join(val) if isinstance(val, list) else str(val))
            self.vars_reg[nom] = v
            ttk.Entry(rg, textvariable=v, width=30).grid(row=r, column=1, sticky="w", padx=6)
        ttk.Button(rg, text="Appliquer", command=self.appliquer_reglages).grid(
            row=len(champs), column=0, columnspan=2, pady=(8, 0))

        op = ttk.LabelFrame(f, text="Options de debug", padding=8)
        op.pack(fill="x", pady=8)
        a = self.app
        ttk.Checkbutton(op, text="Pas à pas : afficher et confirmer chaque bloc de G-code avant envoi",
                        variable=a.var_confirmer).pack(anchor="w")
        ttk.Checkbutton(op, text="Afficher le G-code envoyé dans le journal",
                        variable=a.var_gcode).pack(anchor="w")
        fs = ttk.Frame(op)
        fs.pack(anchor="w", pady=(6, 0))
        ttk.Label(fs, text="Mode simulation - vitesse d'animation (0 = instantané, 1 = temps réel) :").pack(side="left")
        ttk.Scale(fs, from_=0, to=1, variable=a.var_facteur_sim, length=160).pack(side="left", padx=6)
        ttk.Label(f, text="Les réglages s'appliquent tout de suite. Pour les garder, utilisez\n"
                          "« Enregistrer dans morpion_cnc.py » (onglet Positions).",
                  foreground=GRIS).pack(anchor="w")

    def appliquer_reglages(self):
        try:
            nouv = {}
            for nom in ("F_XY_VIDE", "F_XY_CHARGE", "F_Z"):
                nouv[nom] = int(float(self.vars_reg[nom].get().replace(",", ".")))
                assert nouv[nom] > 0
            for nom in ("TEMPO_ASPIRATION", "TEMPO_RELACHE"):
                nouv[nom] = float(self.vars_reg[nom].get().replace(",", "."))
                assert nouv[nom] >= 0
            for nom in ("POMPE_ON", "POMPE_OFF"):
                nouv[nom] = [c.strip() for c in self.vars_reg[nom].get().split(";") if c.strip()]
                assert nouv[nom]
        except (ValueError, AssertionError):
            messagebox.showerror("Erreur", "Valeur invalide (vitesses > 0, temps >= 0, "
                                           "G-code pompe non vide).", parent=self)
            return
        for n, v in nouv.items():
            setattr(m, n, v)
        self.app.log(f"Réglages appliqués : {nouv}", "ok")

    # ------------------------------------------------------------------ Console
    def _onglet_console(self):
        f = ttk.Frame(self.nb, padding=10)
        self.nb.add(f, text="Console G-code")
        f.columnconfigure(0, weight=1)
        f.rowconfigure(1, weight=1)
        rap = ttk.Frame(f)
        rap.grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(rap, text="Raccourcis :").pack(side="left")
        for cmd in ("?", "$$", "$#", "$G", "$I", "$X", "M5"):
            ttk.Button(rap, text=cmd, width=4, command=lambda c=cmd: self.envoyer_console(c)).pack(side="left", padx=1)
        ttk.Button(rap, text="Envoyer un fichier .nc…", command=self.envoyer_fichier_nc).pack(side="left", padx=8)
        self.sortie = scrolledtext.ScrolledText(f, height=16, font=("Courier", 10), state="disabled")
        self.sortie.grid(row=1, column=0, columnspan=2, sticky="nsew", pady=6)
        self.var_cmd = tk.StringVar()
        e = ttk.Entry(f, textvariable=self.var_cmd, font=("Courier", 11))
        e.grid(row=2, column=0, sticky="ew")
        e.bind("<Return>", lambda ev: self.envoyer_console())
        e.bind("<Up>", lambda ev: self._historique(-1))
        e.bind("<Down>", lambda ev: self._historique(1))
        ttk.Button(f, text="Envoyer", command=self.envoyer_console).grid(row=2, column=1, padx=(6, 0))
        ttk.Label(f, text="Les réponses de GRBL ne s'affichent ici qu'en mode « serie » ; en mode "
                          "« ugs », regardez la console d'UGS.", foreground=GRIS).grid(
            row=3, column=0, columnspan=2, sticky="w")
        self.historique, self.idx_hist = [], 0

    def _historique(self, sens):
        if not self.historique:
            return "break"
        self.idx_hist = max(0, min(len(self.historique), self.idx_hist + sens))
        self.var_cmd.set(self.historique[self.idx_hist] if self.idx_hist < len(self.historique) else "")
        return "break"

    def _ecrire_sortie(self, texte):
        self.sortie.config(state="normal")
        self.sortie.insert("end", texte + "\n")
        self.sortie.see("end")
        self.sortie.config(state="disabled")

    def envoyer_console(self, cmd=None):
        ligne = (cmd if cmd is not None else self.var_cmd.get()).strip()
        if not ligne:
            return
        if cmd is None:
            self.historique.append(ligne)
            self.idx_hist = len(self.historique)
            self.var_cmd.set("")
        self._ecrire_sortie(f"> {ligne}")
        self.app.console(ligne, apres=lambda rep: self._ecrire_sortie(
            "\n".join("  " + r for r in (rep or ["(pas de réponse)"]))))

    def envoyer_fichier_nc(self):
        chemin = filedialog.askopenfilename(parent=self, filetypes=[("G-code", "*.nc *.gcode *.ngc *.txt"),
                                                                     ("Tous", "*.*")])
        if not chemin:
            return
        with open(chemin, encoding="utf-8", errors="replace") as f:
            lignes = [l.rstrip() for l in f if l.strip()]
        if messagebox.askyesno("Envoyer", f"Envoyer {len(lignes)} lignes de\n{chemin} ?", parent=self):
            self.app.executer_gcode(os.path.basename(chemin), lambda: (lignes, len(lignes) * 0.5))

    # ----------------------------------------------------------------- IA / jeu
    def _onglet_ia(self):
        f = ttk.Frame(self.nb, padding=10)
        self.nb.add(f, text="IA / jeu")
        self.txt_analyse = tk.Text(f, height=13, width=60, font=("Courier", 11), state="disabled")
        self.txt_analyse.pack(fill="x")
        b = ttk.Frame(f)
        b.pack(fill="x", pady=6)
        ttk.Button(b, text="Actualiser l'analyse", command=self.maj_analyse).pack(side="left")
        ttk.Button(b, text="Suggérer un coup (sur le plateau)", command=self.suggerer).pack(side="left", padx=6)
        a = self.app
        op = ttk.LabelFrame(f, text="Options", padding=8)
        op.pack(fill="x")
        ttk.Checkbutton(op, text="Afficher les scores de l'IA sur le plateau",
                        variable=a.var_scores).pack(anchor="w")
        ttk.Checkbutton(op, text="Mode démo : le robot joue aussi les X (robot contre robot)",
                        variable=a.var_demo).pack(anchor="w")
        ttk.Checkbutton(op, text="Démo en boucle : range et relance automatiquement (test d'endurance)",
                        variable=a.var_boucle).pack(anchor="w")
        ttk.Button(op, text="Remettre le jeu à zéro (sans bouger la machine)",
                   command=a.remise_a_zero_logique).pack(anchor="w", pady=(6, 0))
        ttk.Label(f, text="Score : +n = victoire forcée pour celui qui joue (plus n est grand, plus "
                          "elle est rapide), 0 = nul, -n = défaite si l'adversaire joue parfaitement.",
                  foreground=GRIS, wraplength=760).pack(anchor="w", pady=6)

    def maj_analyse(self):
        p = self.app.plateau
        nx = sum(v == X for v in p.cases.values())
        no = sum(v == O for v in p.cases.values())
        if self.app.partie_en_cours:
            trait = X if self.app.tour_humain else O
        else:
            trait = X if nx <= no else O
        lignes = []
        if p.termine():
            g = p.gagnant()
            lignes.append(f"Partie terminée : {'victoire ' + g if g else 'match nul'}.")
        else:
            sc = m.IARobot(trait, O if trait == X else X).scores(p)
            lignes.append(f"Au tour de : {trait}   ({nx} X, {no} O sur le plateau)\n")
            for r in range(3):
                cel = []
                for c in range(1, 4):
                    k = r * 3 + c
                    cel.append(f"  {p.cases[k]}  " if p.cases[k] else f"{sc[k]:+4d} " if sc[k] else "   0 ")
                lignes.append("   " + "|".join(cel))
                if r < 2:
                    lignes.append("   " + "+".join(["-----"] * 3))
            best = max(sc.values())
            meilleurs = sorted(k for k, v in sc.items() if v == best)
            verdict = ("victoire forcée" if best > 0 else "nul avec un jeu parfait" if best == 0
                       else "défaite si l'adversaire ne se trompe pas")
            lignes.append(f"\nMeilleur(s) coup(s) pour {trait} : {meilleurs}  ->  {verdict}")
            lignes.append(f"Niveau du robot : {self.app.ia_robot.niveau}")
        r = self.app.robot
        lignes.append(f"\nRéserves utilisées : X {r.index_reserve[X]}/{len(m.RESERVE_HUMAIN)}"
                      f"   O {r.index_reserve[O]}/{len(m.RESERVE_ROBOT)}")
        self.txt_analyse.config(state="normal")
        self.txt_analyse.delete("1.0", "end")
        self.txt_analyse.insert("1.0", "\n".join(lignes))
        self.txt_analyse.config(state="disabled")

    def suggerer(self):
        p = self.app.plateau
        if p.termine() or not p.libres():
            return
        trait = X if (self.app.tour_humain or not self.app.partie_en_cours) else O
        sc = m.IARobot(trait, O if trait == X else X).scores(p)
        best = max(sc.values())
        self.app.suggestion = random.choice([k for k, v in sc.items() if v == best])
        self.app.dessiner()

    # ------------------------------------------------------------ Dernier G-code
    def _onglet_gcode(self):
        f = ttk.Frame(self.nb, padding=10)
        self.nb.add(f, text="Dernier G-code")
        self.lbl_titre_gcode = ttk.Label(f, text="(rien envoyé)", font=("Helvetica", 10, "bold"))
        self.lbl_titre_gcode.pack(anchor="w")
        self.txt_gcode = scrolledtext.ScrolledText(f, height=20, font=("Courier", 10), state="disabled")
        self.txt_gcode.pack(fill="both", expand=True, pady=6)
        b = ttk.Frame(f)
        b.pack(fill="x")
        ttk.Button(b, text="Renvoyer ce bloc", command=self.renvoyer).pack(side="left")
        ttk.Button(b, text="Exporter en .nc…", command=self.exporter).pack(side="left", padx=6)

    def maj_dernier_gcode(self):
        e = self.app.envoi
        lignes = e.dernier if e else []
        self.lbl_titre_gcode.config(text=e.dernier_titre if e and e.dernier_titre else "(rien envoyé)")
        self.txt_gcode.config(state="normal")
        self.txt_gcode.delete("1.0", "end")
        self.txt_gcode.insert("1.0", "\n".join(lignes))
        self.txt_gcode.config(state="disabled")

    def renvoyer(self):
        e = self.app.envoi
        if not e or not e.dernier:
            return
        lignes, titre = list(e.dernier), e.dernier_titre
        if messagebox.askyesno("Renvoyer", f"Renvoyer le bloc « {titre} » ?", parent=self):
            self.app.executer_gcode(f"{titre} (renvoi)", lambda: (lignes, len(lignes) * 1.0))

    def exporter(self):
        e = self.app.envoi
        if not e or not e.dernier:
            return
        chemin = filedialog.asksaveasfilename(parent=self, defaultextension=".nc",
                                              filetypes=[("G-code", "*.nc")])
        if chemin:
            with open(chemin, "w", encoding="ascii", errors="replace") as f:
                f.write(f"({e.dernier_titre})\n" + "\n".join(e.dernier) + "\n")
            self.app.log(f"G-code exporté : {chemin}", "ok")


VERSION_MOTEUR_REQUISE = 3


def verifier_moteur(root):
    """Vérifie que morpion_cnc.py est la version prévue pour cette interface.
    Retourne la liste des avertissements (vide si tout va bien)."""
    chemin = os.path.abspath(m.__file__)
    version = getattr(m, "VERSION_MOTEUR", 0)
    manque = [n for n in ("vers_ugs", "depuis_ugs", "changer_point_zero",
                          "decaler_point_zero", "erreurs_configuration", "EnvoiBase")
              if not hasattr(m, n)]
    if version < VERSION_MOTEUR_REQUISE or manque:
        messagebox.showerror(
            "Mauvaise version de morpion_cnc.py",
            "L'interface a chargé ce fichier :\n\n"
            f"{chemin}\n\n"
            f"Ce n'est pas la bonne version (version {version}, il faut la {VERSION_MOTEUR_REQUISE}).\n\n"
            "Remplacez-le par le morpion_cnc.py fourni avec cette interface, dans le "
            "même dossier et avec exactement ce nom (attention aux copies renommées "
            "« morpion_cnc (1).py » par le navigateur).\n\n"
            "Recopiez ensuite vos positions dans sa PARTIE À COMPLÉTER.")
        root.destroy()
        raise SystemExit(1)
    avert = []
    if not hasattr(m, "POINT_ZERO"):
        m.POINT_ZERO = (0.0, 0.0, 0.0)
        avert.append("La ligne POINT_ZERO manque dans la partie à compléter de "
                     "morpion_cnc.py (elle a sans doute été écrasée en recopiant "
                     "d'anciennes positions). Valeur utilisée : (0, 0, 0).\n"
                     "« Enregistrer dans morpion_cnc.py » la remettra dans le fichier.")
    erreurs = m.erreurs_configuration()
    if erreurs:
        avert.append("Problèmes dans la partie à compléter :\n- " + "\n- ".join(erreurs))
    return chemin, avert


def main():
    root = tk.Tk()
    chemin, avertissements = verifier_moteur(root)
    app = Application(root)

    def erreur_bouton(exc, val, tb):
        """Une erreur dans un bouton ou un menu : affichée au lieu d'être perdue."""
        app.log("".join(traceback.format_exception(exc, val, tb)), "erreur")
        messagebox.showerror("Erreur", f"{exc.__name__} : {val}\n\n(détail dans le journal)")
    root.report_callback_exception = erreur_bouton

    app.log(f"Moteur chargé : {chemin}")
    for a in avertissements:
        app.log("*** " + a, "erreur")
        messagebox.showwarning("Configuration", a)
    root.mainloop()


if __name__ == "__main__":
    main()
