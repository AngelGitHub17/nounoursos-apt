"""Centre de jeux NounoursOS : toute la ludothèque au même endroit (Steam, Epic/GOG/Amazon via Heroic,
Lutris, Minecraft), avec le temps de jeu et le mode Jeu activé au lancement."""
import os
import subprocess
import sys
import time

from PyQt6.QtCore import Qt, QSize, QThread, pyqtSignal
from PyQt6.QtGui import QPixmap, QPainter, QColor, QFont, QLinearGradient, QIcon
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget,
                             QListWidgetItem, QListView, QLabel, QComboBox, QPushButton)

from . import stylesheet, read_conf, write_conf, button, label, Toggle, DEMO
from . import jeux_sources as S

COULEURS = {"Steam": "#1B2838", "Epic": "#2A2A2A", "GOG": "#5C2D91", "Amazon": "#146EB4", "Lutris": "#E36F1E",
            "Minecraft": "#3F8E3C"}
W, H = 150, 225


def jaquette(jeu):
    pm = QPixmap(W, H)
    if jeu.get("jaquette") and os.path.exists(jeu["jaquette"]):
        img = QPixmap(jeu["jaquette"])
        if not img.isNull():
            return img.scaled(W, H, Qt.AspectRatioMode.KeepAspectRatioByExpanding,
                              Qt.TransformationMode.SmoothTransformation).copy(0, 0, W, H)
    pm.fill(QColor(COULEURS.get(jeu["source"], "#1B1329")))
    p = QPainter(pm)
    g = QLinearGradient(0, 0, 0, H)
    g.setColorAt(0, QColor(255, 255, 255, 30))
    g.setColorAt(1, QColor(0, 0, 0, 90))
    p.fillRect(pm.rect(), g)
    p.setPen(QColor("white"))
    f = QFont("Inter", 13)
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect().adjusted(12, 12, -12, -40), Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
               jeu["nom"])
    f.setPointSize(9)
    f.setBold(False)
    p.setFont(f)
    p.drawText(pm.rect().adjusted(0, 0, 0, -12), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom,
               jeu["source"])
    p.end()
    return pm


def duree(minutes):
    if not minutes:
        return "jamais lancé"
    return f"{minutes // 60} h {minutes % 60:02d}" if minutes >= 60 else f"{minutes} min"


DEMO_JEUX = [{"id": "steam:1", "nom": "Portal 2", "source": "Steam", "lancer": [], "jaquette": None, "temps": 754,
              "dernier": time.time() - 3600},
             {"id": "heroic:legendary:x", "nom": "Rocket League", "source": "Epic", "lancer": [], "jaquette": None,
              "temps": 2290, "dernier": time.time() - 86400},
             {"id": "lutris:3", "nom": "SuperTuxKart", "source": "Lutris", "lancer": [], "jaquette": None, "temps": 95,
              "dernier": 0},
             {"id": "app:mc", "nom": "NounoursLauncher", "source": "Minecraft", "lancer": [], "jaquette": None,
              "temps": 0, "dernier": 0},
             {"id": "steam:2", "nom": "Stardew Valley", "source": "Steam", "lancer": [], "jaquette": None, "temps": 3125,
              "dernier": time.time() - 7 * 86400},
             {"id": "gog:1", "nom": "The Witcher 3", "source": "GOG", "lancer": [], "jaquette": None, "temps": 0,
              "dernier": 0}]


class Chargeur(QThread):
    fini = pyqtSignal(list)

    def run(self):
        self.fini.emit(DEMO_JEUX if DEMO else S.tous())


class CentreJeux(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Centre de jeux")
        self.setWindowIcon(QIcon.fromTheme("applications-games"))
        self.resize(1100, 760)
        self.jeux = []
        v = QVBoxLayout(self)
        v.setContentsMargins(28, 22, 28, 22)
        v.setSpacing(14)
        h = QHBoxLayout()
        titre = label("Centre de jeux", "title")
        h.addWidget(titre)
        h.addStretch()
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("Rechercher un jeu")
        self.recherche.setFixedWidth(240)
        self.recherche.textChanged.connect(self.remplir)
        h.addWidget(self.recherche)
        self.filtre = QComboBox()
        self.filtre.addItems(["Toutes les sources", "Steam", "Epic", "GOG", "Amazon", "Lutris", "Minecraft"])
        self.filtre.currentIndexChanged.connect(self.remplir)
        h.addWidget(self.filtre)
        self.tri = QComboBox()
        self.tri.addItems(["Joués récemment", "Nom", "Temps de jeu"])
        self.tri.currentIndexChanged.connect(self.remplir)
        h.addWidget(self.tri)
        console = button("Mode Console", "primary",
                         lambda: subprocess.Popen(["nounoursos-console", "lancer"], start_new_session=True))
        console.setToolTip("Toutes vos consoles et vos jeux PC en plein écran, à la manette (Meta+Alt+G)")
        h.addWidget(console)
        v.addLayout(h)
        h2 = QHBoxLayout()
        self.resume = label("Recherche de vos jeux…", "sub")
        h2.addWidget(self.resume)
        h2.addStretch()
        h2.addWidget(label("Mode Jeu au lancement", "sub"))
        self.mode_jeu = Toggle(read_conf("jeux.conf", {"mode_jeu": "true"}).get("mode_jeu") == "true")
        self.mode_jeu.toggled.connect(lambda on: write_conf("jeux.conf", {"mode_jeu": str(on).lower()}))
        h2.addWidget(self.mode_jeu)
        v.addLayout(h2)
        self.grille = QListWidget()
        self.grille.setViewMode(QListView.ViewMode.IconMode)
        self.grille.setResizeMode(QListView.ResizeMode.Adjust)
        self.grille.setMovement(QListView.Movement.Static)
        self.grille.setIconSize(QSize(W, H))
        self.grille.setGridSize(QSize(W + 24, H + 62))
        self.grille.setSpacing(6)
        self.grille.setWordWrap(True)
        self.grille.setFrameShape(QListWidget.Shape.NoFrame)
        self.grille.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.grille.itemActivated.connect(self.lancer)
        self.grille.itemDoubleClicked.connect(self.lancer)
        v.addWidget(self.grille, 1)
        self.vide = QWidget()
        vv = QVBoxLayout(self.vide)
        vv.addStretch()
        vv.addWidget(label("Aucun jeu trouvé pour l'instant.", "title"), 0, Qt.AlignmentFlag.AlignHCenter)
        vv.addWidget(label("Installez des jeux avec Steam, Heroic (Epic, GOG, Amazon) ou Lutris : ils apparaîtront ici.",
                           "sub"), 0, Qt.AlignmentFlag.AlignHCenter)
        hb = QHBoxLayout()
        hb.addStretch()
        for nom, cmd in (("Installer Steam", ["nounoursos-parametres", "jeu"]),
                         ("Installer Heroic", ["flatpak", "install", "-y", "--user", "flathub", "com.heroicgameslauncher.hgl"]),
                         ("Installer Lutris", ["pkexec", "/usr/libexec/nounoursos/nounoursos-root-helper", "jeux-lutris"])):
            hb.addWidget(button(nom, "", lambda _=False, cmd=cmd: subprocess.Popen(cmd, start_new_session=True)))
        hb.addStretch()
        vv.addLayout(hb)
        vv.addStretch()
        self.vide.hide()
        v.addWidget(self.vide, 1)
        self.charger()

    def charger(self):
        self._c = Chargeur()
        self._c.fini.connect(self.recu)
        self._c.start()

    def recu(self, jeux):
        self.jeux = jeux
        total = sum(j["temps"] for j in jeux)
        self.resume.setText(f"{len(jeux)} jeu{'x' if len(jeux) > 1 else ''} · {duree(total)} de jeu au total"
                            if jeux else "")
        self.remplir()

    def remplir(self, *_):
        q = self.recherche.text().strip().lower()
        src = self.filtre.currentText()
        j = [x for x in self.jeux if (not q or q in x["nom"].lower()) and (src.startswith("Toutes") or x["source"] == src)]
        cle = {0: lambda x: (-x["dernier"], x["nom"].lower()), 1: lambda x: x["nom"].lower(),
               2: lambda x: (-x["temps"], x["nom"].lower())}[self.tri.currentIndex()]
        j.sort(key=cle)
        self.grille.clear()
        for x in j:
            it = QListWidgetItem(QIcon(jaquette(x)), f"{x['nom']}\n{duree(x['temps'])}")
            it.setData(Qt.ItemDataRole.UserRole, x)
            it.setToolTip(f"{x['nom']} — {x['source']}")
            self.grille.addItem(it)
        self.grille.setVisible(bool(self.jeux))
        self.vide.setVisible(not self.jeux)

    def lancer(self, it):
        x = it.data(Qt.ItemDataRole.UserRole)
        if DEMO or not x["lancer"]:
            return
        if self.mode_jeu.isChecked():
            subprocess.Popen(["nounoursos-concentration", "activer", "jeu"], start_new_session=True,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.Popen(x["lancer"], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.resume.setText(f"Lancement de {x['nom']}…")


def main():
    app = QApplication(sys.argv)
    app.setDesktopFileName("nounoursos-jeux")
    app.setStyleSheet(stylesheet())
    w = CentreJeux()
    w.show()
    return app.exec()
