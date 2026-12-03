"""Fenêtre « Versions précédentes » (Dolphin › clic droit › Versions précédentes…)."""
import os
import subprocess
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QScrollArea, QFrame,
                             QMessageBox)

from . import stylesheet, button, label, Card, SettingRow
from . import versions as V


def taille(n):
    for u in ("o", "Ko", "Mo", "Go"):
        if n < 1024 or u == "Go":
            return f"{n:.0f} {u}" if u == "o" else f"{n:.1f} {u}".replace(".", ",")
        n /= 1024


class Fenetre(QWidget):
    def __init__(self, chemin):
        super().__init__()
        self.chemin = os.path.realpath(chemin)
        self.setWindowTitle(f"Versions précédentes — {os.path.basename(chemin)}")
        self.setWindowIcon(QIcon.fromTheme("document-open-recent"))
        self.resize(640, 560)
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 20, 22, 18)
        v.addWidget(label(os.path.basename(chemin), "title"))
        v.addWidget(label(os.path.dirname(self.chemin).replace(os.path.expanduser("~"), "~", 1), "sub"))
        self.msg = label("", "sub", wrap=True)
        liste = V.versions(self.chemin)
        zone = QScrollArea()
        zone.setWidgetResizable(True)
        zone.setFrameShape(QFrame.Shape.NoFrame)
        contenu = QWidget()
        cv = QVBoxLayout(contenu)
        cv.setContentsMargins(0, 8, 0, 0)
        card = Card()
        if not liste:
            card.add(SettingRow("Aucune version précédente", "Activez la Capsule temporelle (Paramètres) : elle garde "
                                "une copie de vos fichiers toutes les heures.", None))
        for ver in liste:
            actions = QWidget()
            h = QHBoxLayout(actions)
            h.setContentsMargins(0, 0, 0, 0)
            h.addWidget(button("Ouvrir", None, lambda _=False, x=ver: self.ouvrir(x)))
            h.addWidget(button("Copier à côté", None, lambda _=False, x=ver: self.copier(x)))
            h.addWidget(button("Restaurer", "primary", lambda _=False, x=ver: self.restaurer(x)))
            card.add(SettingRow(V.libelle_date(ver["date"]), f"{ver['source']} · {taille(ver['taille'])}", actions))
        cv.addWidget(card)
        cv.addStretch(1)
        zone.setWidget(contenu)
        v.addWidget(zone, 1)
        v.addWidget(self.msg)

    def ouvrir(self, ver):
        # Ouverte en lecture : c'est une copie de l'instantané, on ne modifie jamais l'original
        subprocess.Popen(["xdg-open", ver["chemin"]], start_new_session=True)

    def copier(self, ver):
        try:
            c = V.copie_a_cote(ver, self.chemin)
            self.msg.setText(f"Copie créée : {os.path.basename(c)}")
        except OSError as e:
            self.msg.setText(f"Impossible de copier : {e.strerror}")

    def restaurer(self, ver):
        r = QMessageBox.question(self, "Restaurer cette version ?",
                                 f"Le fichier actuel ira à la corbeille et sera remplacé par la version "
                                 f"du {V.libelle_date(ver['date']).lower()}.")
        if r != QMessageBox.StandardButton.Yes:
            return
        try:
            V.restaurer(ver, self.chemin)
            self.msg.setText("Version restaurée. L'ancienne est dans la corbeille.")
        except OSError as e:
            self.msg.setText(f"Impossible de restaurer : {e.strerror}")


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Versions précédentes")
    app.setDesktopFileName("nounoursos-versions")
    app.setStyleSheet(stylesheet())
    fichiers = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not fichiers:
        print("usage : nounoursos-versions <fichier>")
        return 2
    w = Fenetre(fichiers[0])
    w.show()
    return app.exec()
