"""Magasin NounoursOS : applications choisies par NounoursCorp, tout le catalogue Debian (AppStream)
et Flathub, installées en un clic. Debian passe par le helper root (pkexec), Flathub s'installe pour
l'utilisateur seul (pas de mot de passe)."""
import json
import os
import re
import shutil
import subprocess
import sys

from PyQt6.QtCore import Qt, QSize, QThread, QProcess, pyqtSignal, QTimer
from PyQt6.QtGui import QIcon, QPixmap, QPainter, QColor, QFont, QLinearGradient
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QListWidget,
                             QListWidgetItem, QScrollArea, QGridLayout, QFrame, QPushButton, QSizePolicy)

from . import stylesheet, button, label, DEMO, HELPER

CATALOGUE = "/usr/share/nounoursos/magasin.json"
ICONES_APPSTREAM = "/var/lib/swcatalog/icons"
FLATHUB = "https://dl.flathub.org/repo/flathub.flatpakrepo"
NOM_PAQUET = re.compile(r"^[a-z0-9][a-z0-9.+-]+$")
NOM_FLATPAK = re.compile(r"^[A-Za-z0-9_.-]+$")


def charger_catalogue():
    try:
        with open(os.environ.get("NOUNOURSOS_MAGASIN", CATALOGUE), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"categories": [], "applis": []}


def paquets_installes(noms):
    """Paquets Debian installés parmi `noms`."""
    if DEMO:
        return {"firefox-esr", "krita", "vlc", "nounours-browser"} & set(noms)
    if not noms:
        return set()
    r = subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${db:Status-Abbrev}\n", *noms],
                       capture_output=True, text=True)
    return {l.split()[0] for l in r.stdout.splitlines() if len(l.split()) > 1 and l.split()[1].startswith("ii")}


def flatpaks_installes():
    if DEMO:
        return {"com.discordapp.Discord"}
    if not shutil.which("flatpak"):
        return set()
    r = subprocess.run(["flatpak", "list", "--app", "--columns=application"], capture_output=True, text=True)
    return {l.strip() for l in r.stdout.splitlines() if l.strip()}


def chercher_debian(texte):
    """Recherche dans le catalogue AppStream de Debian (applications graphiques seulement)."""
    if DEMO:
        return [{"id": "deb:gimp", "nom": "Éditeur d'image GIMP", "resume": "Créer des images et modifier des photos",
                 "apt": "gimp", "icone": "gimp"}]
    try:
        r = subprocess.run(["appstreamcli", "search", "--no-color", texte], capture_output=True, text=True,
                           timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    res, bloc = [], {}
    for ligne in r.stdout.splitlines() + ["---"]:
        if ligne.startswith("---"):
            if "desktop-application" in bloc.get("Identifier", "") and bloc.get("Package"):
                res.append({"id": "deb:" + bloc["Package"], "nom": bloc.get("Name", bloc["Package"]),
                            "resume": bloc.get("Summary", ""), "apt": bloc["Package"],
                            "icone_fichier": bloc.get("Icon", "")})
            bloc = {}
        elif ": " in ligne:
            k, v = ligne.split(": ", 1)
            bloc[k.strip()] = v.strip()
    vus, uniques = set(), []
    for a in res:
        if a["apt"] not in vus:
            vus.add(a["apt"])
            uniques.append(a)
    return uniques[:40]


def chercher_flathub(texte):
    if DEMO or not shutil.which("flatpak"):
        return []
    try:
        r = subprocess.run(["flatpak", "search", "--columns=name,description,application", texte],
                           capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return []
    res = []
    for ligne in r.stdout.splitlines():
        c = ligne.split("\t")
        if len(c) >= 3 and NOM_FLATPAK.match(c[2].strip()):
            res.append({"id": "fp:" + c[2].strip(), "nom": c[0].strip(), "resume": c[1].strip(),
                        "flatpak": c[2].strip(), "icone": c[2].strip()})
    return res[:30]


def icone(appli, taille=56):
    f = appli.get("icone_fichier")
    if f:
        for d in sorted(os.listdir(ICONES_APPSTREAM)) if os.path.isdir(ICONES_APPSTREAM) else []:
            for t in ("128x128", "64x64", "48x48"):
                p = os.path.join(ICONES_APPSTREAM, d, t, f)
                if os.path.exists(p):
                    return QPixmap(p).scaled(taille, taille, Qt.AspectRatioMode.KeepAspectRatio,
                                             Qt.TransformationMode.SmoothTransformation)
    for nom in (appli.get("icone"), appli.get("apt"), appli.get("flatpak")):
        if nom and QIcon.hasThemeIcon(nom):
            return QIcon.fromTheme(nom).pixmap(taille, taille)
    # Pastille avec l'initiale, aux couleurs NounoursOS
    pm = QPixmap(taille, taille)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    g = QLinearGradient(0, 0, taille, taille)
    g.setColorAt(0, QColor("#F5B862"))
    g.setColorAt(1, QColor("#D98A3F"))
    p.setBrush(g)
    p.setPen(Qt.PenStyle.NoPen)
    p.drawRoundedRect(0, 0, taille, taille, taille * 0.24, taille * 0.24)
    p.setPen(QColor("#1B1329"))
    f = QFont("Inter", int(taille * 0.4))
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, (appli.get("nom") or "?")[0].upper())
    p.end()
    return pm


def commande(appli, action):
    """Commande à lancer pour installer ou supprimer l'appli (liste d'arguments)."""
    if appli.get("flatpak"):
        if action == "installer":
            return ["sh", "-c", "flatpak remote-add --user --if-not-exists flathub \"$1\" && "
                    "flatpak install --user -y --noninteractive flathub \"$2\"", "sh", FLATHUB, appli["flatpak"]]
        return ["flatpak", "uninstall", "--user", "-y", "--noninteractive", appli["flatpak"]]
    return ["pkexec", HELPER, "magasin", action, appli["apt"]]


def lancer(appli):
    if appli.get("flatpak"):
        subprocess.Popen(["flatpak", "run", appli["flatpak"]], start_new_session=True)
    elif appli.get("desktop") and shutil.which("gtk-launch"):
        subprocess.Popen(["gtk-launch", appli["desktop"]], start_new_session=True)
    elif appli.get("desktop"):
        subprocess.Popen(["kioclient", "exec", f"/usr/share/applications/{appli['desktop']}.desktop"],
                         start_new_session=True)
    elif shutil.which(appli.get("apt", "")):
        subprocess.Popen([appli["apt"]], start_new_session=True)


class Recherche(QThread):
    fini = pyqtSignal(str, list)

    def __init__(self, texte):
        super().__init__()
        self.texte = texte

    def run(self):
        self.fini.emit(self.texte, chercher_debian(self.texte) + chercher_flathub(self.texte))


class Carte(QFrame):
    """Une appli : icône, nom, résumé, origine et bouton Obtenir / Ouvrir / Supprimer."""

    def __init__(self, magasin, appli):
        super().__init__()
        self.magasin, self.appli = magasin, appli
        self.setObjectName("carteMagasin")
        self.setMinimumSize(300, 120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        h = QHBoxLayout(self)
        h.setContentsMargins(14, 14, 14, 14)
        h.setSpacing(14)
        ic = QLabel()
        ic.setPixmap(icone(appli))
        ic.setFixedSize(56, 56)
        h.addWidget(ic, 0, Qt.AlignmentFlag.AlignTop)
        v = QVBoxLayout()
        v.setSpacing(3)
        nom = QLabel(appli["nom"])
        nom.setStyleSheet("font-weight: 600; font-size: 14px;")
        v.addWidget(nom)
        res = QLabel(appli.get("resume", ""))
        res.setWordWrap(True)
        res.setStyleSheet("opacity: 0.8;")
        v.addWidget(res)
        bas = QHBoxLayout()
        self.origine = QLabel("Flathub" if appli.get("flatpak") else
                              "NounoursCorp" if appli.get("categorie") == "nounourscorp" else "Debian")
        self.origine.setStyleSheet("font-size: 11px; color: palette(mid);")
        bas.addWidget(self.origine)
        bas.addStretch(1)
        self.suppr = QPushButton("Supprimer")
        self.suppr.setFlat(True)
        self.suppr.clicked.connect(lambda: magasin.agir(self, "supprimer"))
        bas.addWidget(self.suppr)
        self.bouton = button("Obtenir", "primary", self.principal)
        self.bouton.setMinimumWidth(96)
        bas.addWidget(self.bouton)
        v.addLayout(bas)
        h.addLayout(v, 1)
        self.maj()

    def installee(self):
        return self.magasin.est_installee(self.appli)

    def maj(self, occupe=None):
        if occupe:
            self.bouton.setText(occupe)
            self.bouton.setEnabled(False)
            self.suppr.hide()
            return
        self.bouton.setEnabled(True)
        ok = self.installee()
        self.bouton.setText("Ouvrir" if ok else "Obtenir")
        self.suppr.setVisible(ok and not self.appli.get("apt", "").startswith("nounoursos"))

    def principal(self):
        if self.installee():
            lancer(self.appli)
        else:
            self.magasin.agir(self, "installer")


class Magasin(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Magasin NounoursOS")
        self.setWindowIcon(QIcon.fromTheme("nounoursos-magasin", QIcon.fromTheme("system-software-install")))
        self.resize(1100, 720)
        self.cat = charger_catalogue()
        self.cartes, self.file, self.proc, self.recherche = [], [], None, None
        self.deb, self.fp = set(), set()
        self.rafraichir_etat()

        racine = QHBoxLayout(self)
        racine.setContentsMargins(0, 0, 0, 0)
        racine.setSpacing(0)
        self.menu = QListWidget()
        self.menu.setObjectName("sidebar")
        self.menu.setFixedWidth(220)
        self.menu.setIconSize(QSize(20, 20))
        for cid, nom, ic in [("une", "À la une", "starred")] + \
                [(c["id"], c["nom"], c["icone"]) for c in self.cat["categories"]] + \
                [("installees", "Installées", "emblem-checked")]:
            it = QListWidgetItem(QIcon.fromTheme(ic), nom)
            it.setData(Qt.ItemDataRole.UserRole, cid)
            it.setSizeHint(QSize(200, 38))
            self.menu.addItem(it)
        self.menu.currentItemChanged.connect(lambda it, _: it and self.afficher(it.data(Qt.ItemDataRole.UserRole)))
        racine.addWidget(self.menu)

        droite = QVBoxLayout()
        droite.setContentsMargins(24, 20, 24, 16)
        droite.setSpacing(14)
        haut = QHBoxLayout()
        self.titre = label("", "title")
        haut.addWidget(self.titre)
        haut.addStretch(1)
        self.champ = QLineEdit()
        self.champ.setPlaceholderText("Chercher une application (Debian et Flathub)…")
        self.champ.setClearButtonEnabled(True)
        self.champ.setMinimumWidth(340)
        self.champ.returnPressed.connect(self.chercher)
        self.champ.textChanged.connect(lambda t: not t and self.menu.currentItem() and
                                       self.afficher(self.menu.currentItem().data(Qt.ItemDataRole.UserRole)))
        haut.addWidget(self.champ)
        maj = button("Mises à jour", None, lambda: subprocess.Popen(["nounoursos-maj"], start_new_session=True))
        haut.addWidget(maj)
        droite.addLayout(haut)
        self.etat = QLabel("")
        self.etat.setWordWrap(True)
        droite.addWidget(self.etat)
        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setFrameShape(QFrame.Shape.NoFrame)
        droite.addWidget(self.zone, 1)
        racine.addLayout(droite, 1)
        self.menu.setCurrentRow(0)

    # --- état ---
    def rafraichir_etat(self):
        self.deb = paquets_installes([a["apt"] for a in self.cat["applis"] if a.get("apt")])
        self.fp = flatpaks_installes()

    def est_installee(self, appli):
        if appli.get("flatpak"):
            return appli["flatpak"] in self.fp
        if appli["apt"] not in self.deb and appli.get("id", "").startswith("deb:"):
            self.deb |= paquets_installes([appli["apt"]])
        return appli["apt"] in self.deb

    # --- affichage ---
    def grille(self, applis, vide="Rien ici pour l'instant."):
        w = QWidget()
        g = QGridLayout(w)
        g.setContentsMargins(0, 0, 8, 0)
        g.setSpacing(12)
        self.cartes = []
        for i, a in enumerate(applis):
            c = Carte(self, a)
            self.cartes.append(c)
            g.addWidget(c, i // 2, i % 2)
        if not applis:
            g.addWidget(QLabel(vide), 0, 0)
        g.setRowStretch(len(applis) // 2 + 1, 1)
        self.zone.setWidget(w)

    def afficher(self, cid):
        noms = {c["id"]: c["nom"] for c in self.cat["categories"]}
        if cid == "une":
            self.titre.setText("À la une")
            applis = [a for a in self.cat["applis"] if a.get("une")]
        elif cid == "installees":
            self.titre.setText("Installées")
            applis = [a for a in self.cat["applis"] if self.est_installee(a)]
        else:
            self.titre.setText(noms.get(cid, ""))
            applis = [a for a in self.cat["applis"] if a.get("categorie") == cid]
        self.etat.setText("")
        self.grille(applis)

    def chercher(self):
        t = self.champ.text().strip()
        if len(t) < 2:
            return
        self.titre.setText(f"« {t} »")
        locales = [a for a in self.cat["applis"] if t.lower() in (a["nom"] + " " + a.get("resume", "")).lower()]
        self.grille(locales, "Recherche en cours…")
        self.etat.setText("Recherche dans Debian et Flathub…")
        self.recherche = Recherche(t)
        self.recherche.fini.connect(lambda texte, res, loc=locales: self.resultats(texte, loc, res))
        self.recherche.start()

    def resultats(self, texte, locales, res):
        if texte != self.champ.text().strip():
            return
        deja = {a.get("apt") for a in locales} | {a.get("flatpak") for a in locales}
        tout = locales + [a for a in res if a.get("apt", a.get("flatpak")) not in deja]
        self.etat.setText(f"{len(tout)} résultat(s)." if tout else "")
        self.grille(tout, "Aucune application trouvée.")

    # --- installation ---
    def agir(self, carte, action):
        self.file.append((carte, action))
        carte.maj("En attente…")
        if not self.proc:
            self.suivant()

    def suivant(self):
        if not self.file:
            self.proc = None
            return
        carte, action = self.file.pop(0)
        carte.maj("Installation…" if action == "installer" else "Suppression…")
        if DEMO:
            QTimer.singleShot(800, lambda: self.termine(carte, action, 0, ""))
            self.proc = True
            return
        cmd = commande(carte.appli, action)
        self.proc = QProcess(self)
        self.proc.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.proc.finished.connect(lambda code, _s, c=carte, a=action, p=self.proc:
                                   self.termine(c, a, code, bytes(p.readAll()).decode(errors="replace")))
        self.proc.start(cmd[0], cmd[1:])

    def termine(self, carte, action, code, sortie):
        nom = carte.appli["nom"]
        if DEMO:
            (self.fp if carte.appli.get("flatpak") else self.deb).__getattribute__(
                "add" if action == "installer" else "discard")(carte.appli.get("flatpak") or carte.appli["apt"])
        else:
            self.rafraichir_etat()
            if carte.appli.get("id", "").startswith("deb:"):
                self.deb |= paquets_installes([carte.appli["apt"]])
        if code == 0:
            self.etat.setText(f"{nom} est installée." if action == "installer" else f"{nom} a été supprimée.")
        elif code in (126, 127):
            self.etat.setText("Action annulée.")
        else:
            derniere = [l for l in sortie.strip().splitlines() if l.strip()][-1:] or [""]
            self.etat.setText(f"Échec pour {nom} : {derniere[0]}")
        try:
            carte.maj()
        except RuntimeError:
            pass  # la carte a disparu (autre catégorie affichée)
        self.suivant()


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Magasin NounoursOS")
    app.setDesktopFileName("nounoursos-magasin")
    app.setStyleSheet(stylesheet())
    chemins = QIcon.themeSearchPaths()
    for d in (os.path.expanduser("~/.local/share/icons"), "/usr/share/icons",
              os.path.expanduser("~/.local/share/flatpak/exports/share/icons"),
              "/var/lib/flatpak/exports/share/icons"):
        if d not in chemins and os.path.isdir(d):
            chemins.append(d)
    QIcon.setThemeSearchPaths(chemins)
    if QIcon.themeName() in ("", "hicolor"):
        QIcon.setThemeName("Papirus")
    w = Magasin()
    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        w.champ.setText(sys.argv[1])
        w.chercher()
    w.show()
    return app.exec()
