"""Fenêtre « Récupérer une installation » : fichiers, applications et réglages d'un autre système."""
import os
import subprocess
import sys

from PyQt6.QtCore import Qt, QThread, pyqtSignal, QProcess, QUrl
from PyQt6.QtGui import QIcon, QDesktopServices
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget, QProgressBar,
                             QFileDialog, QMessageBox)

from . import stylesheet, label, button, Card, SettingRow, Toggle, DEMO, HELPER
from .parametres import page, finish, real_icon
from . import recuperation as R


def taille(octets, exacte=True):
    if octets < 1024 ** 2:
        t = f"{max(1, octets // 1024)} Ko" if octets else "vide"
    elif octets < 1024 ** 3:
        t = f"{octets / 1024 ** 2:.0f} Mo"
    else:
        t = f"{octets / 1024 ** 3:.1f} Go".replace(".", ",")
    return t if exacte else "plus de " + t


def icone(nom, taille_px=30):
    for n in nom.split("|"):
        if QIcon.hasThemeIcon(n):
            return QIcon.fromTheme(n).pixmap(taille_px, taille_px)
    return real_icon("", taille_px, key="migration")


ICONES = {
    "fichiers:DOCUMENTS": "folder-documents", "fichiers:PICTURES": "folder-pictures|folder-images",
    "fichiers:MUSIC": "folder-music", "fichiers:VIDEOS": "folder-videos", "fichiers:DESKTOP": "user-desktop|folder-desktop",
    "fichiers:DOWNLOAD": "folder-download|folder-downloads", "fichiers:TEMPLATES": "folder-templates",
    "fichiers:PUBLICSHARE": "folder-public|folder-publicshare", "fichiers:onedrive": "folder-cloud|folder-remote",
    "reglages:firefox": "firefox-esr|firefox", "reglages:thunderbird": "thunderbird",
    "reglages:chrome": "google-chrome|chromium", "reglages:chromium": "chromium|chromium-browser",
    "reglages:obs": "com.obsproject.Studio|obs", "reglages:minecraft": "minecraft-launcher|minecraft|applications-games",
    "reglages:vscode": "com.visualstudio.code|visual-studio-code|code", "reglages:polices": "preferences-desktop-font",
    "reglages:steam": "steam|com.valvesoftware.Steam", "reglages:ssh": "dialog-password|ssh",
    "reglages:gnupg": "gnupg|kgpg|dialog-password", "reglages:fond": "preferences-desktop-wallpaper",
    "reglages:favoris": "bookmarks|bookmark-new",
}


def icone_appli(a):
    from .magasin import icone as icone_magasin
    return icone_magasin({"nom": a["nom"], "flatpak": a.get("flatpak"), "apt": a.get("apt"),
                          "icone": {"libreoffice": "libreoffice-startcenter", "kate": "org.kde.kate"}.get(
                              a.get("apt"), a.get("flatpak") or a.get("apt"))}, 28)


class Travail(QThread):
    """Exécute une fonction hors de l'interface."""
    fini = pyqtSignal(object, str)

    def __init__(self, fonction):
        super().__init__()
        self.fonction = fonction

    def run(self):
        try:
            self.fini.emit(self.fonction(), "")
        except Exception as e:                       # message lisible pour l'utilisateur
            self.fini.emit(None, str(e) or e.__class__.__name__)


class Copie(QThread):
    etape = pyqtSignal(str, int)          # titre, pourcentage
    element_fini = pyqtSignal(str, bool)

    def __init__(self, elements):
        super().__init__()
        self.elements = elements

    def run(self):
        for e in self.elements:
            self.etape.emit(e["titre"], 0)
            try:
                ok = R.copier(e, lambda p, t=e["titre"]: self.etape.emit(t, p))
            except OSError:
                ok = False
            self.element_fini.emit(e["titre"], ok)


class Recuperer(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Récupérer une installation")
        self.setWindowIcon(QIcon.fromTheme("transform-move", QIcon.fromTheme("go-next")))
        self.resize(780, 640)
        self.partition = None
        self.profil = None
        self.travaux = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.pile = QStackedWidget()
        lay.addWidget(self.pile)
        self.accueil()

    # --- Outils -------------------------------------------------------------------------
    def montrer(self, w):
        ancien = self.pile.currentWidget()
        self.pile.addWidget(w)
        self.pile.setCurrentWidget(w)
        if ancien is not None:
            self.pile.removeWidget(ancien)
            ancien.deleteLater()

    def attendre(self, titre, texte):
        pg = page(titre, texte)
        barre = QProgressBar()
        barre.setRange(0, 0)
        barre.setTextVisible(False)
        barre.setFixedHeight(6)
        pg.body.addWidget(barre)
        self.montrer(finish(pg))

    def lancer(self, fonction, suite):
        t = Travail(fonction)
        t.fini.connect(suite)
        self.travaux.append(t)
        t.start()

    # --- 1. Source ----------------------------------------------------------------------
    def accueil(self):
        pg = page("Récupérer une installation",
                  "Reprenez vos fichiers, vos applications et leurs réglages depuis un autre système : "
                  "Windows ou Linux installé sur un autre disque ou une autre partition, ou une sauvegarde "
                  "sur un disque externe. Rien n'est modifié sur l'ancien système, et rien n'est écrasé ici.")
        card = Card()
        parts = R.partitions() if not DEMO else [
            {"chemin": "/dev/nvme1n1p3", "nom": "Windows", "taille": 476 * 1024 ** 3, "fs": "ntfs", "type": "windows",
             "montage": "/tmp/fw", "modele": "Samsung SSD 980", "chiffre": False},
            {"chemin": "/dev/sda2", "nom": "", "taille": 238 * 1024 ** 3, "fs": "btrfs", "type": "linux",
             "montage": "/tmp/fl", "modele": "Crucial MX500", "chiffre": False}]
        for p in parts:
            genre = {"windows": "Windows", "linux": "Linux", "chiffre": "Disque chiffré"}[p["type"]]
            if p["type"] == "windows" and p["fs"] == "bitlocker":
                genre = "Windows (BitLocker)"
            titre = f"{genre} · {taille(p['taille'])}" + (f" · « {p['nom']} »" if p["nom"] and p["nom"] != genre else "")
            detail = " · ".join(x for x in (p["modele"], p["chemin"], p["fs"].upper()) if x)
            ic = icone("drive-harddisk-system|drive-harddisk" if p["type"] != "chiffre" else "drive-harddisk-encrypted|drive-harddisk")
            r = SettingRow(titre, detail, None, ic, chevron=True)
            r.clicked.connect(lambda p=p: self.ouvrir_partition(p))
            card.add(r)
        r = SettingRow("Un dossier ou un disque externe…", "Une sauvegarde, un dossier personnel copié, "
                       "un ancien disque branché en USB", None, icone("folder-open|folder"), chevron=True)
        r.clicked.connect(self.choisir_dossier)
        card.add(r)
        pg.body.addWidget(card)
        if not parts:
            pg.body.addWidget(label("Aucun autre système trouvé sur les disques de cet ordinateur. Branchez l'ancien "
                                    "disque (un boîtier USB suffit), puis actualisez.", "sub", wrap=True))
        bas = QHBoxLayout()
        bas.addStretch()
        bas.addWidget(button("Actualiser", slot=self.accueil))
        pg.body.addLayout(bas)
        self.montrer(finish(pg))

    def ouvrir_partition(self, p):
        if p["chiffre"]:
            QMessageBox.information(self, "Disque chiffré",
                                    "Ce disque est protégé par un mot de passe. Ouvrez-le une fois dans Dolphin "
                                    "(il vous demandera le mot de passe, ou la clé de récupération BitLocker), "
                                    "puis revenez ici et cliquez sur Actualiser.")
            subprocess.Popen(["dolphin"], start_new_session=True) if not DEMO else None
            return
        self.partition = p
        self.attendre("Ouverture du disque…", "Le disque est ouvert en lecture seule : rien n'y sera modifié.")
        self.lancer(lambda: R.analyser(R.ouvrir(p)), self.profils_trouves)

    def choisir_dossier(self):
        d = QFileDialog.getExistingDirectory(self, "Dossier à récupérer", os.path.expanduser("~"))
        if not d:
            return
        self.partition = None
        self.attendre("Lecture du dossier…", d)
        self.lancer(lambda: R.analyser(d), self.profils_trouves)

    # --- Depuis l'installateur ---------------------------------------------------------------
    PLAN_INSTALLATION = "/etc/nounoursos/installation-windows.json"
    FAIT = os.path.expanduser("~/.config/nounoursos/recuperation-installation.fait")

    @classmethod
    def plan_installation(cls):
        """Plan écrit par l'installateur (étape « Windows »), s'il n'a pas encore servi."""
        if os.path.exists(cls.FAIT):
            return None
        try:
            import json
            with open(os.environ.get("NOUNOURSOS_PLAN_INSTALLATION", cls.PLAN_INSTALLATION), encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            return None

    def depuis_installation(self):
        plan = self.plan_installation()
        if not plan:
            return self.accueil()
        self.plan = plan
        self.preselection = {"linux": {(a.get("apt") or a.get("flatpak")) for a in plan.get("linux", [])},
                             "winboat": {a["nom"] for a in plan.get("winboat", [])}}
        uuid = (plan.get("partition") or {}).get("uuid")
        part = next((p for p in R.partitions() if uuid and p.get("uuid") == uuid), None) if not DEMO else None
        if plan.get("recuperer") and part:
            return self.ouvrir_partition(part)
        # Windows n'est plus là (disque effacé) ou fichiers non demandés : les applications seulement
        self.profil = {"systeme": plan.get("systeme", "Windows"), "compte": ", ".join(plan.get("comptes", [])),
                       "type": "windows", "base": "", "systeme_racine": None}
        self.note_installation = ("Windows n'est plus sur le disque : ses fichiers n'ont pas pu être récupérés. "
                                  "Vos applications, elles, peuvent l'être." if plan.get("recuperer") else None)
        applis = [dict(a, cle="applis:" + (a.get("apt") or a.get("flatpak")), defaut=True)
                  for a in plan.get("linux", [])]
        winboat = [{"nom": a["nom"], "winget": a.get("winget"), "winboat_defaut": True, "linux": None,
                    "deja_linux": False} for a in plan.get("winboat", [])]
        self.choix(([], [], (applis, [], []), winboat), "")

    # --- 2. Compte -------------------------------------------------------------------------
    def profils_trouves(self, profils, erreur):
        if erreur or not profils:
            QMessageBox.warning(self, "Rien à récupérer",
                                erreur or "Je ne trouve ni compte Windows ni dossier personnel Linux à cet endroit.")
            self.fermer_source()
            return self.accueil()
        if len(profils) == 1:
            return self.choisir_profil(profils[0])
        prevus = (getattr(self, "plan", None) or {}).get("comptes", [])
        if len(prevus) == 1 and any(p["compte"] == prevus[0] for p in profils):
            return self.choisir_profil(next(p for p in profils if p["compte"] == prevus[0]))
        pg = page("Quel compte ?", f"Plusieurs comptes existent sur {profils[0]['systeme']}.")
        card = Card()
        for p in profils:
            r = SettingRow(p["compte"], p["base"], None, icone("user-identity|system-users"), chevron=True)
            r.clicked.connect(lambda p=p: self.choisir_profil(p))
            card.add(r)
        pg.body.addWidget(card)
        self.montrer(finish(pg))

    def choisir_profil(self, profil):
        self.profil = profil
        self.attendre(f"Je regarde ce qu'il y a sur {profil['systeme']}…",
                      "Fichiers, applications installées et réglages : cela prend quelques secondes.")

        def inventaire():
            winboat = R.applis_windows(profil) if profil["type"] == "windows" else []
            return R.fichiers(profil), R.reglages(profil), R.applications(profil), winboat
        self.lancer(inventaire, self.choix)

    # --- 3. Choix ---------------------------------------------------------------------------
    def choix(self, res, erreur):
        if erreur:
            QMessageBox.warning(self, "Lecture impossible", erreur)
            return self.accueil()
        fichiers, reglages, (applis, deja_la, introuvables), winboat = res
        self.deja_la, self.introuvables = deja_la, introuvables
        p = self.profil
        pg = page(f"Depuis {p['systeme']}", f"Compte « {p['compte']} ». Choisissez ce que vous voulez retrouver ici.")
        self.choix_elements = []          # (toggle, element, genre)

        def bloc(titre, explication, lignes):
            if not lignes:
                return
            pg.body.addSpacing(8)
            t_bloc = label(titre)
            t_bloc.setStyleSheet("font-size: 12.5pt; font-weight: 600;")
            pg.body.addWidget(t_bloc)
            if explication:
                pg.body.addWidget(label(explication, "sub", wrap=True))
            card = Card()
            for texte, sous, element, genre, actif, pixmap in lignes:
                t = Toggle(actif)
                t.toggled.connect(self.maj_total)
                card.add(SettingRow(texte, sous, t, pixmap))
                self.choix_elements.append((t, element, genre))
            pg.body.addWidget(card)

        pre = getattr(self, "preselection", None)
        if pre:
            for a in applis:
                a["defaut"] = (a.get("apt") or a.get("flatpak")) in pre["linux"]
            for a in winboat:
                a["winboat_defaut"] = a["nom"] in pre["winboat"]
        if getattr(self, "note_installation", None):
            pg.body.addWidget(label(self.note_installation, "sub", wrap=True))
        bloc("Vos fichiers", "Copiés dans vos dossiers ; un fichier qui existe déjà ici n'est jamais remplacé.",
             [(f["titre"], taille(f["taille"], f["exacte"]), f, "copie", True, icone(ICONES.get(f["cle"], "folder"), 28))
              for f in fichiers])
        bloc("Vos applications",
             "Installées depuis Debian ou Flathub. Quand le logiciel n'existe pas pour Linux, un équivalent "
             "est proposé (décoché : à vous de voir).",
             [(a["nom"], (f"À la place de {a['origine']}" if a["equivalent"] else f"Depuis {a['origine']}")
               + (" · Flathub" if a.get("flatpak") else ""), a, "appli", a["defaut"], icone_appli(a)) for a in applis])
        if deja_la:
            pg.body.addWidget(label("Déjà présentes sur NounoursOS : " + ", ".join(sorted(deja_la)) + ".", "sub",
                                    wrap=True))
        winboat = [a for a in winboat if R.utile_dans_winboat(a)]
        if winboat:
            from . import winboat_transfert as T
            present = T.installe()
            bloc("Garder dans WinBoat (version Windows)",
                 "Les logiciels sans vraie version Linux (Photoshop, Office, Visual Studio…) sont réinstallés "
                 "dans le Windows de WinBoat, qui s'ouvre comme une application de NounoursOS."
                 + ("" if present else " WinBoat n'est pas installé : activez-le dans Paramètres › Fonctions, "
                                       "l'installation se fera ensuite toute seule."),
                 [(a["nom"], "Version Windows" + ("" if a["winget"] else " (recherchée par son nom)"), a, "winboat",
                   a["winboat_defaut"], icone("winboat|preferences-system-windows", 28)) for a in winboat])
        bloc("Vos réglages", None,
             [(r["titre"], r["resume"] + (f" · {taille(r['taille'], r['exacte'])}" if r["taille"] else ""), r,
               "copie", r["defaut"], icone(ICONES.get(r["cle"], "preferences-other"), 28)) for r in reglages])
        if not self.choix_elements:
            pg.body.addWidget(label("Ce compte ne contient rien à récupérer.", "sub"))
        self.total = label("", "sub")
        bas = QHBoxLayout()
        bas.addWidget(self.total, 1)
        bas.addWidget(button("Retour", slot=lambda: (self.fermer_source(), self.accueil())))
        self.bouton_go = button("Récupérer", "primary", self.lancer_recuperation)
        bas.addWidget(self.bouton_go)
        pg.body.addSpacing(8)
        pg.body.addLayout(bas)
        self.montrer(finish(pg))
        self.maj_total()

    def maj_total(self, *_):
        a_copier = sum(e["taille"] for t, e, g in self.choix_elements if t.isChecked() and g == "copie")
        n_applis = sum(1 for t, e, g in self.choix_elements if t.isChecked() and g in ("appli", "winboat"))
        libre = R.espace_libre()
        texte = f"À copier : {taille(a_copier)} · libre ici : {taille(libre)}"
        if n_applis:
            texte += f" · {n_applis} application" + ("s" if n_applis > 1 else "") + " à installer"
        trop = a_copier > libre * 0.95
        self.total.setText(texte + (" : pas assez de place, décochez quelque chose." if trop else ""))
        self.bouton_go.setEnabled(not trop and any(t.isChecked() for t, _e, _g in self.choix_elements))

    # --- 4. Récupération ------------------------------------------------------------------
    def lancer_recuperation(self):
        self.a_copier = [e for t, e, g in self.choix_elements if t.isChecked() and g == "copie"]
        self.a_installer = [e for t, e, g in self.choix_elements if t.isChecked() and g == "appli"]
        self.a_winboat = [e for t, e, g in self.choix_elements if t.isChecked() and g == "winboat"]
        if self.a_winboat:
            from . import winboat_transfert as T
            T.ecrire_plan([{"nom": a["nom"], "winget": a["winget"]} for a in self.a_winboat],
                          self.profil.get("systeme", "Windows"))
        self.faits, self.echecs = [], []
        pg = page("Récupération en cours…", "Vous pouvez continuer à utiliser l'ordinateur. Gardez la fenêtre ouverte.")
        self.etat = label("", "sub", wrap=True)
        self.barre = QProgressBar()
        self.barre.setFixedHeight(8)
        self.barre.setTextVisible(False)
        self.journal = label("", "sub", wrap=True)
        pg.body.addWidget(self.etat)
        pg.body.addWidget(self.barre)
        pg.body.addWidget(self.journal)
        self.montrer(finish(pg))
        self.n_total = len(self.a_copier) + (1 if self.a_installer else 0)
        self.n_fait = 0
        if self.a_copier:
            self.copie = Copie(self.a_copier)
            self.copie.etape.connect(self.progression)
            self.copie.element_fini.connect(self.element_fini)
            self.copie.finished.connect(self.installer)
            self.copie.start()
        else:
            self.installer()

    def progression(self, titre, pct):
        self.etat.setText(f"Copie : {titre}")
        part = 100 / max(1, self.n_total)
        self.barre.setRange(0, 100)
        self.barre.setValue(int(self.n_fait * part + pct * part / 100))

    def element_fini(self, titre, ok):
        self.n_fait += 1
        (self.faits if ok else self.echecs).append(titre)
        self.journal.setText("\n".join([f"{t} : fait" for t in self.faits] + [f"{t} : en partie" for t in self.echecs]))

    def installer(self):
        self.cmds = R.commandes_installation(self.a_installer, HELPER)
        self.installes = []
        self.installer_suivant()

    def installer_suivant(self):
        if not self.cmds or DEMO:
            if DEMO:
                self.installes = list(self.a_installer)
            return self.termine()
        source, cmd = self.cmds.pop(0)
        noms = [a["nom"] for a in self.a_installer if (source == "Flathub") == bool(a.get("flatpak"))]
        self.etat.setText(f"Installation depuis {source} : {', '.join(noms)}"
                          + (" (votre mot de passe va être demandé)" if source == "Debian" else ""))
        self.barre.setRange(0, 0)
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)

        def fin(code, _statut, source=source, noms=noms):
            if code == 0:
                self.installes += [a for a in self.a_installer if a["nom"] in noms]
                self.faits.append(f"Applications ({source})")
            else:
                self.echecs.append(f"Applications ({source}) : " + ", ".join(noms))
            self.installer_suivant()
        self.proc.finished.connect(fin)
        self.proc.start(cmd[0], cmd[1:])

    # --- 5. Fin ----------------------------------------------------------------------------------
    def termine(self):
        self.fermer_source()
        if getattr(self, "plan", None):
            os.makedirs(os.path.dirname(self.FAIT), exist_ok=True)
            open(self.FAIT, "w").close()
        rapport = R.rapport(self.profil, self.faits, self.echecs, self.installes, self.deja_la, self.introuvables)
        pg = page("C'est fait", "Vos affaires sont arrivées." if not self.echecs else
                  "Presque tout est arrivé. Le compte rendu indique ce qui manque.")
        card = Card()
        for t in self.faits:
            card.add(SettingRow(t, None, label("Fait", "sub")))
        for t in self.echecs:
            card.add(SettingRow(t, "Fichiers illisibles, disque plein ou installation refusée", label("En partie", "sub")))
        pg.body.addWidget(card)
        conseils = []
        if any(e["cle"] == "reglages:firefox" for e in self.a_copier):
            conseils.append("Firefox reprendra votre ancien profil au prochain lancement (fermez-le s'il est ouvert).")
        if any(e["cle"] == "reglages:steam" for e in self.a_copier):
            conseils.append("Dans Steam, les jeux récupérés apparaissent installés ; Steam les vérifie puis les lance "
                            "avec Proton.")
        if any(e["cle"] == "reglages:obs" for e in self.a_copier) and self.profil["type"] == "windows":
            conseils.append("Dans OBS, les sources qui pointaient vers un fichier de Windows (image, vidéo) sont "
                            "à rechoisir.")
        if getattr(self, "a_winboat", None):
            from . import winboat_transfert as T
            n = len(self.a_winboat)
            e = T.etat()
            conseils.append(
                f"{n} application{'s' if n > 1 else ''} Windows à installer dans WinBoat : "
                + ("Windows est prêt, cliquez sur « Installer dans WinBoat »." if e == "pret" else
                   "NounoursOS vous préviendra dès que le Windows de WinBoat sera prêt (ouvrez WinBoat une "
                   "première fois pour l'installer)."))
        if self.introuvables:
            conseils.append("Sans équivalent trouvé : " + ", ".join(sorted(set(self.introuvables))) +
                            ". Cherchez-les dans le Magasin.")
        for c in conseils:
            pg.body.addWidget(label(c, "sub", wrap=True))
        bas = QHBoxLayout()
        bas.addStretch()
        if getattr(self, "a_winboat", None):
            from . import winboat_transfert as T
            if T.etat() == "pret":
                bas.addWidget(button("Installer dans WinBoat", slot=T.lancer))
        bas.addWidget(button("Compte rendu", slot=lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(rapport))))
        bas.addWidget(button("Ouvrir mes fichiers", slot=lambda: QDesktopServices.openUrl(
            QUrl.fromLocalFile(os.path.expanduser("~")))))
        bas.addWidget(button("Terminer", "primary", self.close))
        pg.body.addLayout(bas)
        self.montrer(finish(pg))

    def fermer_source(self):
        if self.partition and not DEMO:
            try:
                R.fermer(self.partition)
            except Exception:
                pass
        self.partition = None

    def closeEvent(self, e):
        self.fermer_source()
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("nounoursos-recuperer")
    app.setApplicationDisplayName("Récupérer une installation")
    app.setDesktopFileName("nounoursos-recuperer")
    app.setStyleSheet(stylesheet(scoped=True))
    w = Recuperer()
    w.show()
    if "--installation" in sys.argv:                        # choix faits dans l'installateur
        w.depuis_installation()
    elif len(sys.argv) > 1 and os.path.isdir(sys.argv[1]):     # nounoursos-recuperer <dossier>
        w.partition = None
        w.attendre("Lecture du dossier…", sys.argv[1])
        w.lancer(lambda: R.analyser(sys.argv[1]), w.profils_trouves)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
