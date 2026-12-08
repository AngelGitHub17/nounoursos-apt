"""Installer NounoursOS : l'installateur de NounoursOS (remplace Calamares, gardé pour le mode avancé).

Interface PyQt6 lancée par l'utilisateur de la session d'essai ; le travail est fait en root par
nounoursos-installateur-moteur (sudo dans la session d'essai, sinon pkexec), qui renvoie des lignes JSON.
Étapes : Bienvenue, Région et clavier, Disque, Compte, Fonctions, Windows (si trouvé), Résumé,
Installation, Terminé.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata

from PyQt6.QtCore import Qt, QProcess, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication, QWidget, QHBoxLayout, QVBoxLayout, QStackedWidget, QLabel, QLineEdit,
                             QComboBox, QSlider, QProgressBar, QCheckBox, QScrollArea, QFrame, QRadioButton,
                             QButtonGroup, QPlainTextEdit, QSizePolicy)

from . import stylesheet, label, button, logo_pixmap, Card, SettingRow, Toggle, colors, os_release, nom_version

MOTEUR = os.environ.get("NOUNOURSOS_INSTALL_MOTEUR", "/usr/libexec/nounoursos/nounoursos-installateur-moteur")
FONCTIONS = os.environ.get("NOUNOURSOS_FONCTIONS", "/usr/share/nounoursos/fonctions.json")
DEMO = os.environ.get("NOUNOURSOS_DEMO") == "1"
Go = 1000 ** 3

LANGUES = [("fr_FR.UTF-8", "Français (France)"), ("fr_BE.UTF-8", "Français (Belgique)"),
           ("fr_CA.UTF-8", "Français (Canada)"), ("fr_CH.UTF-8", "Français (Suisse)"),
           ("en_US.UTF-8", "English (United States)"), ("en_GB.UTF-8", "English (United Kingdom)"),
           ("de_DE.UTF-8", "Deutsch"), ("es_ES.UTF-8", "Español"), ("it_IT.UTF-8", "Italiano"),
           ("pt_PT.UTF-8", "Português"), ("nl_NL.UTF-8", "Nederlands")]
CLAVIERS = [("fr", "", "Français (AZERTY)"), ("fr", "bepo", "Français (BÉPO)"), ("fr", "mac", "Français (Mac)"),
            ("be", "", "Belge (AZERTY)"), ("ch", "fr", "Suisse romand (QWERTZ)"), ("ca", "fr", "Canadien français"),
            ("us", "", "Anglais américain (QWERTY)"), ("gb", "", "Anglais britannique"),
            ("de", "", "Allemand (QWERTZ)"), ("es", "", "Espagnol"), ("it", "", "Italien")]
FUSEAUX = ["Europe/Paris", "Europe/Brussels", "Europe/Zurich", "Europe/Luxembourg", "Europe/Monaco",
           "America/Montreal", "America/Toronto", "Indian/Reunion", "America/Guadeloupe", "America/Martinique",
           "America/Cayenne", "Pacific/Noumea", "Pacific/Tahiti", "Indian/Mayotte", "Africa/Abidjan",
           "Africa/Dakar", "Africa/Casablanca", "Africa/Algiers", "Africa/Tunis", "Europe/London", "UTC"]
ETAPES = ["Bienvenue", "Région", "Disque", "Compte", "Fonctions", "Windows", "Résumé", "Installation", "Terminé"]
DIAPOS = [("Retour en arrière", "Avant chaque mise à jour, NounoursOS prend un instantané du système. Si quelque "
                                "chose ne va pas, on redémarre sur l'état d'avant."),
          ("Vos applications Windows", "Celles qui n'existent que sous Windows s'ouvrent dans WinBoat, comme des "
                                       "fenêtres de NounoursOS."),
          ("Paramètres tout-en-un", "Wi-Fi, écrans, thèmes, sauvegarde, pilotes : tout est au même endroit, et la "
                                    "recherche trouve chaque réglage."),
          ("L'assistant (Meta+N)", "Demandez « mets le mode sombre » ou « rappelle-moi demain à 9 h » : il s'en "
                                   "occupe."),
          ("Sauvegarde et Capsule temporelle", "Vos fichiers gardent leurs versions précédentes, sur ce disque "
                                               "ou ailleurs."),
          ("Doux dehors, solide dedans.", "NounoursOS est basé sur Debian : la même solidité, des mises à jour "
                                          "de sécurité pendant des années.")]


def taille(o):
    if o is None:
        return "?"
    return f"{o / Go:.0f} Go" if o >= 10 * Go else f"{o / Go:.1f} Go".replace(".", ",")


def slug(t, defaut="moi"):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    t = re.sub(r"[^a-z0-9]+", "", t.split()[0] if t.split() else "")
    return (t if t and t[0].isalpha() else defaut)[:24]


def commande_root(args):
    """sudo sans mot de passe dans la session d'essai, sinon pkexec."""
    if os.geteuid() == 0:
        return args
    if subprocess.run(["sudo", "-n", "true"], capture_output=True).returncode == 0:
        return ["sudo", "-n", "--preserve-env=NOUNOURSOS_PY"] + args
    return ["pkexec"] + args


# =====================================================================================
# Analyse en arrière-plan
# =====================================================================================

class Analyse(QThread):
    fini = pyqtSignal(dict, str)

    def run(self):
        if DEMO:
            return self.fini.emit(DEMO_ANALYSE, "")
        try:
            r = subprocess.run(commande_root([MOTEUR, "analyser"]), capture_output=True, text=True, timeout=600)
        except (OSError, subprocess.TimeoutExpired) as e:
            return self.fini.emit({}, f"L'analyse des disques a échoué : {e}")
        for l in r.stdout.splitlines():
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if "analyse" in d:
                return self.fini.emit(d["analyse"], "")
            if "erreur" in d:
                return self.fini.emit({}, d["erreur"])
        self.fini.emit({}, "L'analyse des disques n'a rien renvoyé." + (" " + r.stderr[-300:] if r.stderr else ""))


DEMO_ANALYSE = {"uefi": True, "disques": [{
    "chemin": "/dev/nvme0n1", "nom": "Samsung SSD 980", "taille": 512 * Go, "table": "gpt", "usb": False,
    "efi": "/dev/nvme0n1p1", "partitions": [
        {"chemin": "/dev/nvme0n1p1", "taille": 100 * 1024 ** 2, "fs": "vfat", "numero": 1},
        {"chemin": "/dev/nvme0n1p3", "taille": 480 * Go, "fs": "ntfs", "numero": 3}],
    "windows": {"partition": "/dev/nvme0n1p3", "systeme": "Windows 11 Famille", "comptes": ["Paul"],
                "fichiers": 46 * Go, "elements": 9, "taille_min": 118 * Go, "etat": "ok",
                "applis": [{"nom": "Google Chrome", "linux": {"nom": "Chromium"}, "winget": "Google.Chrome",
                            "winboat_defaut": False},
                           {"nom": "Microsoft Office", "linux": {"nom": "LibreOffice"}, "winget": "Microsoft.Office",
                            "winboat_defaut": True},
                           {"nom": "OBS Studio", "linux": {"nom": "OBS Studio"}, "winget": "OBSProject.OBSStudio",
                            "winboat_defaut": False},
                           {"nom": "Photoshop", "linux": None, "winget": None, "winboat_defaut": True}]},
    "autres_systemes": []}]}


# =====================================================================================
# Fenêtre
# =====================================================================================

class Installateur(QWidget):
    def __init__(self):
        super().__init__()
        rel = os_release()
        self.nom_systeme = nom_version(rel.get("VERSION_ID", ""), "NounoursOS") if rel.get("VERSION_ID") \
            else "NounoursOS"
        self.setWindowTitle("Installer NounoursOS")
        self.setWindowIcon(QIcon.fromTheme("nounoursos"))
        self.analyse = None
        self.plan = {}
        racine = QHBoxLayout(self)
        racine.setContentsMargins(0, 0, 0, 0)
        racine.setSpacing(0)
        # Barre latérale
        cote = QFrame()
        cote.setObjectName("cote")
        cote.setFixedWidth(210)
        cote.setStyleSheet("#cote { background: #1B1329; } #cote QLabel { color: #EDE6DC; }")
        cl = QVBoxLayout(cote)
        cl.setContentsMargins(18, 26, 18, 18)
        cl.setSpacing(4)
        lg = QLabel()
        lg.setPixmap(logo_pixmap(72))
        cl.addWidget(lg, 0, Qt.AlignmentFlag.AlignHCenter)
        cl.addSpacing(18)
        self.reperes = []
        for nom in ETAPES:
            l = QLabel(nom)
            l.setContentsMargins(12, 7, 12, 7)
            self.reperes.append(l)
            cl.addWidget(l)
        cl.addStretch()
        sig = QLabel("Doux dehors, solide dedans.")
        sig.setStyleSheet("color: #A89FB2; font-size: 8.5pt;")
        cl.addWidget(sig)
        racine.addWidget(cote)
        # Pages
        droite = QVBoxLayout()
        droite.setContentsMargins(36, 30, 36, 22)
        droite.setSpacing(14)
        self.pile = QStackedWidget()
        droite.addWidget(self.pile, 1)
        bas = QHBoxLayout()
        self.lien_avance = button("Partitionnement avancé…", None, self._avance)
        self.lien_avance.setFlat(True)
        bas.addWidget(self.lien_avance)
        bas.addStretch()
        self.b_prec = button("Précédent", None, self._precedent)
        self.b_suiv = button("Suivant", "primary", self._suivant)
        bas.addWidget(self.b_prec)
        bas.addWidget(self.b_suiv)
        droite.addLayout(bas)
        racine.addLayout(droite, 1)
        self.pages = [self._p_bienvenue(), self._p_region(), self._p_disque(), self._p_compte(),
                      self._p_fonctions(), self._p_windows(), self._p_resume(), self._p_installation(), self._p_fin()]
        for p in self.pages:
            self.pile.addWidget(p)
        self.resize(980, 660)
        self._aller(0)
        self._lancer_analyse()

    # --- navigation -----------------------------------------------------------------------
    def _windows_utile(self):
        d = self._disque()
        return bool(d and d.get("windows") and self._mode() in ("cote", "remplacer-windows")
                    and d["windows"].get("etat") == "ok")

    def _aller(self, i):
        self.pile.setCurrentIndex(i)
        for j, l in enumerate(self.reperes):
            actif = j == i
            masque = ETAPES[j] == "Windows" and not self._windows_utile() and self.analyse is not None
            l.setVisible(not masque)
            l.setStyleSheet("background: #F5B862; color: #1B1329; border-radius: 8px; font-weight: 600;" if actif
                            else ("color: #EDE6DC;" if j < i else "color: #A89FB2;"))
        nom = ETAPES[i]
        self.b_prec.setVisible(0 < i < 7)
        self.b_suiv.setVisible(i < 7)
        self.lien_avance.setVisible(nom == "Disque")
        self.b_suiv.setText({"Bienvenue": "Commencer", "Résumé": "Installer"}.get(nom, "Suivant"))
        if nom == "Résumé":
            self._remplir_resume()
        if nom == "Windows":
            self._remplir_windows()
        self._valider()

    def _suivant(self):
        i = self.pile.currentIndex()
        if ETAPES[i] == "Résumé":
            return self._installer()
        j = i + 1
        if ETAPES[j] == "Windows" and not self._windows_utile():
            j += 1
        self._aller(j)

    def _precedent(self):
        i = self.pile.currentIndex() - 1
        if ETAPES[i] == "Windows" and not self._windows_utile():
            i -= 1
        self._aller(max(0, i))

    def _valider(self):
        nom = ETAPES[self.pile.currentIndex()]
        ok, msg = True, ""
        if nom == "Disque":
            ok, msg = self._disque_valide()
            self.d_erreur.setText(msg)
        elif nom == "Compte":
            ok, msg = self._compte_valide()
            self.c_erreur.setText(msg)
        self.b_suiv.setEnabled(ok)

    def _avance(self):
        """Calamares, pour partitionner à la main ou chiffrer le disque."""
        if shutil.which("calamares-install-debian") or shutil.which("calamares"):
            subprocess.Popen(["nounoursos-installer", "--avance"])
            self.close()

    # --- pages ----------------------------------------------------------------------------
    def _page(self, titre, texte=None):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(12)
        t = label(titre)
        t.setStyleSheet("font-size: 19pt; font-weight: 600;")
        l.addWidget(t)
        if texte:
            l.addWidget(label(texte, "sub", wrap=True))
        return w, l

    def _p_bienvenue(self):
        w, l = self._page(f"Bienvenue dans {self.nom_systeme}")
        l.addWidget(label("Quelques questions, puis NounoursOS s'installe sur cet ordinateur. Comptez une "
                          "vingtaine de minutes. Vous pouvez continuer à utiliser la session d'essai pendant "
                          "l'installation.", "sub", wrap=True))
        card = Card()
        self.langue = QComboBox()
        for code, nom in LANGUES:
            self.langue.addItem(nom, code)
        card.add(SettingRow("Langue du système", "Menus, dates et formats de NounoursOS.", self.langue))
        l.addWidget(card)
        avant = Card()
        avant.add(SettingRow("Branchez l'ordinateur sur secteur", "Une coupure pendant l'installation peut rendre "
                             "l'ordinateur impossible à démarrer.", None))
        avant.add(SettingRow("Sauvegardez ce qui compte", "Surtout si vous choisissez d'effacer un disque.", None))
        l.addWidget(avant)
        l.addStretch()
        return w

    def _p_region(self):
        w, l = self._page("Région et clavier")
        card = Card()
        self.fuseau = QComboBox()
        self.fuseau.setEditable(True)
        try:
            import zoneinfo
            tous = sorted(z for z in zoneinfo.available_timezones() if "/" in z and not z.startswith(("Etc/", "SystemV")))
        except Exception:
            tous = []
        for z in FUSEAUX + [z for z in tous if z not in FUSEAUX]:
            self.fuseau.addItem(z.replace("_", " "), z)
        card.add(SettingRow("Fuseau horaire", None, self.fuseau))
        self.clavier = QComboBox()
        for disp, var, nom in CLAVIERS:
            self.clavier.addItem(nom, (disp, var))
        card.add(SettingRow("Clavier", None, self.clavier))
        self.essai = QLineEdit()
        self.essai.setPlaceholderText("Tapez ici pour essayer : é è à ç @ €")
        card.add(SettingRow("Essai", "Le clavier de la session d'essai ; celui choisi s'appliquera après "
                            "l'installation.", self.essai))
        l.addWidget(card)
        l.addStretch()
        return w

    def _p_disque(self):
        w, l = self._page("Où installer NounoursOS ?")
        self.d_etat = label("Recherche des disques…", "sub", wrap=True)
        l.addWidget(self.d_etat)
        card = Card()
        self.disque = QComboBox()
        self.disque.setMinimumWidth(320)
        self.disque.currentIndexChanged.connect(self._disque_change)
        card.add(SettingRow("Disque", None, self.disque))
        l.addWidget(card)
        self.modes = QButtonGroup(self)
        self.modes.idToggled.connect(lambda *_: self._mode_change())
        self.cartes_mode = {}
        mcard = Card()
        for i, (cle, titre, texte) in enumerate((
                ("remplacer-windows", "Remplacer Windows en gardant mes fichiers",
                 "Vos documents, photos, réglages et la liste de vos applications sont copiés dans NounoursOS, "
                 "puis Windows est supprimé et sa place rendue à NounoursOS."),
                ("cote", "Installer à côté de Windows",
                 "Windows reste là ; on choisit au démarrage. Sa partition est réduite, rien n'est supprimé."),
                ("effacer", "Effacer le disque et installer NounoursOS",
                 "Tout ce qui se trouve sur ce disque est supprimé."))):
            rb = QRadioButton()
            self.modes.addButton(rb, i)
            row = SettingRow(titre, texte, rb)
            self.cartes_mode[cle] = (rb, row)
            mcard.add(row)
        l.addWidget(mcard)
        # Partage de place (à côté de Windows)
        self.partage = QWidget()
        pl = QVBoxLayout(self.partage)
        pl.setContentsMargins(4, 0, 4, 0)
        self.curseur = QSlider(Qt.Orientation.Horizontal)
        self.curseur.valueChanged.connect(self._partage_change)
        self.partage_txt = label("", "sub")
        pl.addWidget(self.curseur)
        pl.addWidget(self.partage_txt)
        l.addWidget(self.partage)
        self.d_info = label("", "sub", wrap=True)
        l.addWidget(self.d_info)
        self.d_erreur = label("", wrap=True)
        self.d_erreur.setStyleSheet("color: #C0392B;")
        l.addWidget(self.d_erreur)
        l.addStretch()
        return w

    def _p_compte(self):
        w, l = self._page("Votre compte")
        card = Card()
        self.c_nom_complet = QLineEdit()
        self.c_nom_complet.setPlaceholderText("Prénom Nom")
        self.c_nom = QLineEdit()
        self.c_nom.setPlaceholderText("prenom")
        self.c_machine = QLineEdit()
        self.c_mdp = QLineEdit()
        self.c_mdp.setEchoMode(QLineEdit.EchoMode.Password)
        self.c_mdp2 = QLineEdit()
        self.c_mdp2.setEchoMode(QLineEdit.EchoMode.Password)
        self.c_auto = Toggle(False)
        self._nom_touche = self._machine_touchee = False
        self.c_nom.textEdited.connect(lambda: setattr(self, "_nom_touche", True))
        self.c_machine.textEdited.connect(lambda: setattr(self, "_machine_touchee", True))
        self.c_nom_complet.textChanged.connect(self._nom_complet_change)
        for e in (self.c_nom, self.c_machine, self.c_mdp, self.c_mdp2):
            e.textChanged.connect(self._valider)
            e.setMinimumWidth(260)
        card.add(SettingRow("Votre nom", None, self.c_nom_complet))
        card.add(SettingRow("Nom d'utilisateur", "En minuscules, sans espace.", self.c_nom))
        card.add(SettingRow("Nom de l'ordinateur", "Visible par les autres appareils du réseau.", self.c_machine))
        card.add(SettingRow("Mot de passe", None, self.c_mdp))
        card.add(SettingRow("Confirmer le mot de passe", None, self.c_mdp2))
        card.add(SettingRow("Ouvrir la session sans mot de passe", "Le mot de passe reste demandé pour les "
                            "réglages importants.", self.c_auto))
        l.addWidget(card)
        self.c_erreur = label("", wrap=True)
        self.c_erreur.setStyleSheet("color: #C0392B;")
        l.addWidget(self.c_erreur)
        l.addStretch()
        return w

    def _p_fonctions(self):
        w, l = self._page("Fonctions de NounoursOS", "Décochez ce dont vous n'avez pas besoin. Tout se réactive "
                                                       "ensuite dans Paramètres › Fonctions.")
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        dedans = QWidget()
        dl = QVBoxLayout(dedans)
        dl.setContentsMargins(0, 0, 0, 0)
        self.f_cases = {}
        try:
            with open(FONCTIONS, encoding="utf-8") as f:
                fonctions = json.load(f)
        except (OSError, ValueError):
            fonctions = []
        groupes = []
        for x in fonctions:
            if x["groupe"] not in groupes:
                groupes.append(x["groupe"])
        for g in groupes:
            dl.addWidget(label(g, "section"))
            card = Card()
            for x in fonctions:
                if x["groupe"] == g:
                    t = Toggle(True)
                    self.f_cases[x["cle"]] = t
                    card.add(SettingRow(x["nom"], x["desc"], t))
            dl.addWidget(card)
        dl.addStretch()
        zone.setWidget(dedans)
        l.addWidget(zone, 1)
        return w

    def _p_windows(self):
        w, l = self._page("Vos applications Windows")
        self.w_texte = label("", "sub", wrap=True)
        l.addWidget(self.w_texte)
        self.w_recuperer = Toggle(True)
        self.w_rec_card = Card()
        self.w_rec_card.add(SettingRow("Récupérer mes fichiers au premier démarrage", "Documents, images, musique, "
                                       "favoris et réglages des applications, copiés depuis Windows.",
                                       self.w_recuperer))
        l.addWidget(self.w_rec_card)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        self.w_dedans = QWidget()
        self.w_liste = QVBoxLayout(self.w_dedans)
        self.w_liste.setContentsMargins(0, 0, 0, 0)
        zone.setWidget(self.w_dedans)
        l.addWidget(zone, 1)
        self.w_choix = []
        return w

    def _p_resume(self):
        w, l = self._page("Prêt à installer")
        self.r_texte = QLabel()
        self.r_texte.setWordWrap(True)
        self.r_texte.setTextFormat(Qt.TextFormat.RichText)
        l.addWidget(self.r_texte)
        self.r_alerte = label("", wrap=True)
        self.r_alerte.setStyleSheet("color: #C0392B; font-weight: 600;")
        l.addWidget(self.r_alerte)
        l.addStretch()
        return w

    def _p_installation(self):
        w, l = self._page("Installation de NounoursOS")
        self.i_diapo_t = label("")
        self.i_diapo_t.setStyleSheet("font-size: 14pt; font-weight: 600; margin-top: 30px;")
        self.i_diapo = label("", "sub", wrap=True)
        self.i_diapo.setMinimumHeight(60)
        l.addWidget(self.i_diapo_t)
        l.addWidget(self.i_diapo)
        l.addStretch()
        self.i_barre = QProgressBar()
        self.i_barre.setRange(0, 1000)
        self.i_barre.setTextVisible(False)
        l.addWidget(self.i_barre)
        self.i_etape = label("Préparation…", "sub")
        l.addWidget(self.i_etape)
        self.i_details = QPlainTextEdit()
        self.i_details.setReadOnly(True)
        self.i_details.setVisible(False)
        self.i_details.setMaximumHeight(160)
        l.addWidget(self.i_details)
        b = button("Afficher les détails", None, lambda: self.i_details.setVisible(not self.i_details.isVisible()))
        b.setFlat(True)
        l.addWidget(b, 0, Qt.AlignmentFlag.AlignLeft)
        self._diapo = 0
        self.t_diapo = QTimer(self)
        self.t_diapo.timeout.connect(self._diapo_suivante)
        return w

    def _p_fin(self):
        w, l = self._page("")
        self.f_titre = l.itemAt(0).widget()
        self.f_texte = label("", "sub", wrap=True)
        l.addWidget(self.f_texte)
        l.addStretch()
        r = QHBoxLayout()
        self.f_journal = button("Ouvrir le journal", None, lambda: subprocess.Popen(
            ["xdg-open", "/var/log/nounoursos-installation.log"]))
        r.addWidget(self.f_journal)
        r.addStretch()
        self.f_rester = button("Rester dans la session d'essai", None, self.close)
        self.f_redem = button("Redémarrer maintenant", "primary", self._redemarrer)
        r.addWidget(self.f_rester)
        r.addWidget(self.f_redem)
        l.addLayout(r)
        return w

    # --- disque ---------------------------------------------------------------------------
    def _lancer_analyse(self):
        self._analyse = Analyse()
        self._analyse.fini.connect(self._analyse_finie)
        self._analyse.start()

    def _analyse_finie(self, a, erreur):
        self.analyse = a or {"disques": []}
        self.disque.clear()
        for d in self.analyse.get("disques", []):
            txt = f"{d['nom']} ({taille(d['taille'])})"
            if d.get("windows"):
                txt += f" · {d['windows'].get('systeme', 'Windows')}"
            if d.get("usb"):
                txt += " · USB"
            self.disque.addItem(txt, d["chemin"])
        if erreur:
            self.d_etat.setText(erreur)
        elif not self.analyse.get("disques"):
            self.d_etat.setText("Aucun disque d'au moins 20 Go n'a été trouvé.")
        else:
            self.d_etat.setText("Choisissez le disque et la façon d'installer.")
        self._disque_change()
        self._aller(self.pile.currentIndex())

    def _disque(self):
        if not self.analyse:
            return None
        c = self.disque.currentData()
        return next((d for d in self.analyse.get("disques", []) if d["chemin"] == c), None)

    def _mode(self):
        i = self.modes.checkedId()
        return ["remplacer-windows", "cote", "effacer"][i] if i >= 0 else None

    def _disque_change(self):
        d = self._disque()
        win = d.get("windows") if d else None
        for cle in ("remplacer-windows", "cote"):
            rb, row = self.cartes_mode[cle]
            row.setVisible(bool(win))
        if win:
            self.cartes_mode["remplacer-windows"][0].setChecked(True)
            part = next((p for p in d["partitions"] if p["chemin"] == win["partition"]), None)
            if part and win.get("taille_min"):
                mini = int((win["taille_min"] + 8 * 1024 ** 3) / Go) + 1
                maxi = int((part["taille"] - 20 * 1024 ** 3) / Go)
                self.curseur.setRange(20, max(20, int(part["taille"] / Go) - mini))
                self.curseur.setValue(max(20, min(int(part["taille"] / Go / 2), maxi)))
        else:
            self.cartes_mode["effacer"][0].setChecked(True)
        self._mode_change()

    def _mode_change(self):
        d = self._disque()
        mode = self._mode()
        self.partage.setVisible(mode == "cote")
        win = d.get("windows") if d else None
        info = ""
        if mode == "remplacer-windows" and win:
            info = (f"{len(win.get('comptes', []))} compte(s) Windows, environ {taille(win.get('fichiers'))} de "
                    f"fichiers et réglages à garder, {len(win.get('applis', []))} applications repérées.")
        elif mode == "effacer" and d:
            autres = [p for p in d.get("partitions", []) if p.get("fs")]
            if autres:
                info = f"Les {len(autres)} partitions de ce disque seront supprimées."
        self.d_info.setText(info)
        self._partage_change()
        if hasattr(self, "b_suiv"):
            self._valider()

    def _partage_change(self):
        d = self._disque()
        if not d or not d.get("windows"):
            return
        part = next((p for p in d["partitions"] if p["chemin"] == d["windows"]["partition"]), None)
        if part:
            n = self.curseur.value()
            self.partage_txt.setText(f"NounoursOS : {n} Go     ·     Windows : {int(part['taille'] / Go) - n} Go")

    def _disque_valide(self):
        d = self._disque()
        mode = self._mode()
        if not d or not mode:
            return False, ""
        win = d.get("windows")
        if mode in ("cote", "remplacer-windows"):
            messages = {"bitlocker": "Windows est chiffré avec BitLocker : désactivez-le dans Windows, puis "
                                     "relancez l'installateur.",
                        "hiberne": "Windows n'est pas complètement arrêté (démarrage rapide). Redémarrez sous "
                                   "Windows, maintenez Maj en cliquant sur Arrêter, puis relancez l'installation.",
                        "sale": "Le disque de Windows doit être vérifié (chkdsk /f dans Windows) avant d'être réduit.",
                        "illisible": "La partition de Windows ne peut pas être lue."}
            if not win or win.get("etat") != "ok":
                return False, messages.get((win or {}).get("etat"), "")
            part = next((p for p in d["partitions"] if p["chemin"] == win["partition"]), None)
            if mode == "remplacer-windows":
                libre = part["taille"] - (win["taille_min"] or part["taille"]) - 1024 ** 3
                if libre < (win.get("fichiers") or 0) * 1.1 + 2 * 1024 ** 3:
                    return False, ("Windows est trop plein pour copier vos fichiers à côté : faites de la place dans "
                                   "Windows ou copiez vos fichiers sur un disque externe.")
            if mode == "cote" and self.curseur.maximum() <= 20 and self.curseur.value() < 20:
                return False, "Windows n'a pas assez de place libre pour accueillir NounoursOS à côté."
        return True, ""

    # --- compte ---------------------------------------------------------------------------
    def _nom_complet_change(self, t):
        if not self._nom_touche:
            self.c_nom.setText(slug(t, ""))
        if not self._machine_touchee:
            self.c_machine.setText(("pc-de-" + slug(t, "")) if slug(t, "") else "")
        self._valider()

    def _compte_valide(self):
        nom = self.c_nom.text()
        if not self.c_nom_complet.text().strip():
            return False, ""
        if not re.fullmatch(r"[a-z_][a-z0-9_-]{0,31}", nom) or nom in ("root", "admin", "nounours", "daemon"):
            return False, "Nom d'utilisateur : lettres minuscules et chiffres, sans espace."
        if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", self.c_machine.text().lower()):
            return False, "Nom de l'ordinateur : lettres, chiffres et tirets."
        if not self.c_mdp.text():
            return False, ""
        if self.c_mdp.text() != self.c_mdp2.text():
            return False, "Les deux mots de passe sont différents." if self.c_mdp2.text() else ""
        return True, ""

    # --- Windows --------------------------------------------------------------------------
    def _remplir_windows(self):
        d = self._disque()
        win = d.get("windows") if d else None
        while self.w_liste.count():
            it = self.w_liste.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        self.w_choix = []
        if not win:
            return
        remplacer = self._mode() == "remplacer-windows"
        self.w_rec_card.setVisible(not remplacer)
        self.w_texte.setText(
            (f"Vos fichiers ({taille(win.get('fichiers'))}) seront copiés dans votre dossier personnel avant que "
             f"Windows soit supprimé. " if remplacer else "") +
            "Pour chaque application : sa version Linux (ou un équivalent) s'installe au premier démarrage, ou "
            "la version Windows est gardée dans WinBoat, qui l'ouvre comme une fenêtre de NounoursOS.")
        card = Card()
        for i, a in enumerate(win.get("applis", [])):
            c = QComboBox()
            if a.get("linux"):
                c.addItem(f"Version Linux : {a['linux'].get('nom', a['nom'])}", "linux")
            c.addItem("Garder dans WinBoat", "winboat")
            c.addItem("Ne pas garder", "rien")
            if a.get("winboat_defaut") or not a.get("linux"):
                c.setCurrentIndex(c.findData("winboat"))
            self.w_choix.append((i, c))
            card.add(SettingRow(a["nom"], None, c))
        if not win.get("applis"):
            card.add(SettingRow("Aucune application repérée", None, None))
        self.w_liste.addWidget(card)
        self.w_liste.addStretch()

    # --- résumé et plan ----------------------------------------------------------------------
    def _construire_plan(self):
        d = self._disque()
        mode = self._mode()
        disp, var = self.clavier.currentData()
        plan = {"disque": d["chemin"], "mode": mode, "langue": self.langue.currentData(),
                "clavier": {"disposition": disp, "variante": var}, "fuseau": self.fuseau.currentData(),
                "machine": self.c_machine.text().lower(),
                "utilisateur": {"nom": self.c_nom.text(), "nom_complet": self.c_nom_complet.text().strip(),
                                "mot_de_passe": self.c_mdp.text(), "connexion_auto": self.c_auto.isChecked()},
                "fonctions": [k for k, t in self.f_cases.items() if t.isChecked()] + ["toujours"]}
        if mode == "cote":
            plan["taille_nounoursos"] = self.curseur.value() * Go
        if mode in ("cote", "remplacer-windows"):
            plan["windows"] = {"recuperer": self.w_recuperer.isChecked(),
                               "linux": [i for i, c in self.w_choix if c.currentData() == "linux"],
                               "winboat": [i for i, c in self.w_choix if c.currentData() == "winboat"]}
            if plan["windows"]["winboat"] and "winboat" not in plan["fonctions"]:
                plan["fonctions"].append("winboat")
        return plan

    def _remplir_resume(self):
        d = self._disque()
        mode = self._mode()
        if not d or not mode:
            return
        win = d.get("windows") or {}
        lignes = [f"<b>Disque</b> : {d['nom']} ({taille(d['taille'])})"]
        if mode == "effacer":
            lignes.append("<b>Installation</b> : tout le disque pour NounoursOS")
            alerte = f"Tout le contenu de {d['nom']} sera effacé."
        elif mode == "cote":
            lignes.append(f"<b>Installation</b> : à côté de {win.get('systeme', 'Windows')}, "
                          f"{self.curseur.value()} Go pour NounoursOS")
            alerte = ""
        else:
            lignes.append(f"<b>Installation</b> : à la place de {win.get('systeme', 'Windows')}")
            lignes.append(f"<b>Fichiers gardés</b> : environ {taille(win.get('fichiers'))} "
                          f"({', '.join(win.get('comptes', []))})")
            alerte = (f"{win.get('systeme', 'Windows')} et ses programmes seront supprimés après la copie de vos "
                      "fichiers. Les fichiers qui ne sont pas dans votre dossier personnel (autres disques, "
                      "dossiers à la racine de C:) ne sont pas copiés.")
        lignes.append(f"<b>Compte</b> : {self.c_nom_complet.text().strip()} ({self.c_nom.text()}), "
                      f"ordinateur « {self.c_machine.text().lower()} »")
        lignes.append(f"<b>Langue et clavier</b> : {self.langue.currentText()}, {self.clavier.currentText()}, "
                      f"{self.fuseau.currentText()}")
        eteintes = [t for k, t in self.f_cases.items() if not t.isChecked()]
        if eteintes:
            lignes.append(f"<b>Fonctions décochées</b> : {len(eteintes)}")
        if mode != "effacer" and self.w_choix:
            nl = sum(1 for _i, c in self.w_choix if c.currentData() == "linux")
            nw = sum(1 for _i, c in self.w_choix if c.currentData() == "winboat")
            lignes.append(f"<b>Applications</b> : {nl} en version Linux, {nw} dans WinBoat")
        self.r_texte.setText("<br><br>".join(lignes))
        self.r_alerte.setText(alerte)

    # --- installation -----------------------------------------------------------------------
    def _installer(self):
        plan = self._construire_plan()
        self._aller(7)
        self._diapo_suivante()
        self.t_diapo.start(9000)
        if DEMO:
            self._demo_pas = 0
            t = QTimer(self)
            t.timeout.connect(lambda: self._ligne({"pourcent": min(100, self._demo_pas * 7),
                                                   "detail": "Copie de NounoursOS"}) or setattr(
                self, "_demo_pas", self._demo_pas + 1) or (self._demo_pas > 15 and (t.stop(), self._fin(True, ""))))
            t.start(150)
            return
        fd, chemin = tempfile.mkstemp(prefix="nounoursos-plan-", suffix=".json")
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False)
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.SeparateChannels)
        self._tampon = ""
        self._erreur = ""
        self._termine = False
        self.proc.readyReadStandardOutput.connect(self._lire)
        self.proc.readyReadStandardError.connect(
            lambda: self.i_details.appendPlainText(bytes(self.proc.readAllStandardError()).decode(errors="replace")))
        self.proc.finished.connect(lambda code, _s: self._fin(self._termine, self._erreur or (
            "" if code == 0 else "L'installation s'est arrêtée (mot de passe refusé ?).")))
        cmd = commande_root([MOTEUR, "installer", chemin])
        self.proc.start(cmd[0], cmd[1:])

    def _lire(self):
        self._tampon += bytes(self.proc.readAllStandardOutput()).decode(errors="replace")
        *lignes, self._tampon = self._tampon.split("\n")
        for l in lignes:
            try:
                d = json.loads(l)
            except ValueError:
                continue
            if "erreur" in d:
                self._erreur = d["erreur"]
            elif d.get("fin"):
                self._termine = True
            else:
                self._ligne(d)

    def _ligne(self, d):
        self.i_barre.setValue(int(d.get("pourcent", 0) * 10))
        if d.get("detail") and d["detail"] != self.i_etape.text():
            self.i_etape.setText(d["detail"])
            self.i_details.appendPlainText(f"{d.get('pourcent', 0):5.1f} %  {d['detail']}")

    def _diapo_suivante(self):
        t, x = DIAPOS[self._diapo % len(DIAPOS)]
        self.i_diapo_t.setText(t)
        self.i_diapo.setText(x)
        self._diapo += 1

    def _fin(self, ok, erreur):
        self.t_diapo.stop()
        self._aller(8)
        if ok:
            self.f_titre.setText("NounoursOS est installé")
            self.f_texte.setText("Retirez la clé USB quand l'écran devient noir, puis laissez l'ordinateur "
                                 "redémarrer. " + ("Vos applications choisies s'installeront à la première "
                                                   "connexion à Internet." if self._mode() != "effacer" else ""))
            self.f_journal.setVisible(False)
        else:
            self.f_titre.setText("L'installation n'a pas pu se terminer")
            self.f_texte.setText(erreur or "Erreur inconnue.")
            self.f_redem.setVisible(False)

    def _redemarrer(self):
        subprocess.Popen(["systemctl", "reboot"])

    def closeEvent(self, e):
        if getattr(self, "proc", None) and self.proc.state() != QProcess.ProcessState.NotRunning:
            e.ignore()                      # jamais d'arrêt au milieu d'une installation
            return
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("nounoursos-installateur")
    app.setApplicationDisplayName("Installer NounoursOS")
    app.setDesktopFileName("nounoursos-installer")
    app.setStyleSheet(stylesheet())
    w = Installateur()
    w.show()
    return app.exec()
