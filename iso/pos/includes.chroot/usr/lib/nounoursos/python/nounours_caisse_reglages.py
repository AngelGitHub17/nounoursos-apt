"""NounoursOS for POS — écran de réglage de la caisse (affiché au premier démarrage, puis protégé
par le code administrateur). Tourne dans la session kiosque (cage), en plein écran, au tactile."""
import os
import sys

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QGridLayout, QLabel, QLineEdit,
                             QComboBox, QCheckBox, QPushButton, QFrame, QInputDialog, QScrollArea)

import nounours_caisse as K

MIEL, PRUNE = "#D98A3F", "#1B1329"
STYLE = f"""
QWidget {{ background: #F6F2EE; color: {PRUNE}; font-family: Inter; font-size: 17px; }}
QFrame#carte {{ background: white; border: 1px solid #E6DED6; border-radius: 18px; }}
QFrame#carte QLabel, QFrame#carte QCheckBox {{ background: transparent; }}
QLabel#titre {{ font-size: 34px; font-weight: 700; }}
QLabel#sous {{ color: #7A6E7E; font-size: 15px; }}
QLineEdit, QComboBox {{ background: white; border: 1px solid #D9CEC3; border-radius: 10px; padding: 6px 12px;
                        min-height: 30px; }}
QScrollArea {{ border: none; background: transparent; }}
QPushButton {{ background: white; border: 1px solid #D9CEC3; border-radius: 12px; padding: 12px 22px; }}
QPushButton#principal {{ background: {MIEL}; color: white; border: none; font-weight: 700; }}
QCheckBox::indicator {{ width: 24px; height: 24px; }}
"""


class Reglages(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Réglages de la caisse")
        self.c = K.lire()
        racine = QVBoxLayout(self)
        racine.setContentsMargins(48, 28, 48, 24)
        racine.setSpacing(18)
        t = QLabel("NounoursOS for POS")
        t.setObjectName("titre")
        racine.addWidget(t)
        s = QLabel("Réglez ce poste de caisse. Vous pourrez revenir ici plus tard avec le code administrateur.")
        s.setObjectName("sous")
        racine.addWidget(s)

        carte = QFrame()
        carte.setObjectName("carte")
        g = QGridLayout(carte)
        g.setContentsMargins(28, 24, 28, 24)
        g.setHorizontalSpacing(20)
        g.setVerticalSpacing(10)
        ligne = 0

        def ajouter(libelle, w, aide=""):
            nonlocal ligne
            l = QLabel(libelle)
            l.setFont(QFont("Inter", 12, QFont.Weight.DemiBold))
            g.addWidget(l, ligne, 0, Qt.AlignmentFlag.AlignTop)
            g.addWidget(w, ligne, 1)
            if aide:
                a = QLabel(aide)
                a.setObjectName("sous")
                a.setWordWrap(True)
                g.addWidget(a, ligne + 1, 1)
                ligne += 1
            ligne += 1

        self.magasin = QLineEdit(self.c.get("magasin", ""))
        self.magasin.setPlaceholderText("ex. Boulangerie du Centre")
        ajouter("Nom du magasin", self.magasin)
        self.mode = QComboBox()
        if os.path.exists("/usr/bin/nounourspos"):
            self.mode.addItem("Application NounoursPOS", "app")
        self.mode.addItem("Caisse en ligne (adresse web)", "web")
        self.mode.setCurrentIndex(max(0, self.mode.findData(self.c.get("mode", "web"))))
        ajouter("Logiciel de caisse", self.mode)
        self.url = QLineEdit(self.c.get("url", ""))
        self.url.setPlaceholderText("https://…  (NounoursCaisseService ou une autre caisse web)")
        ajouter("Adresse de la caisse", self.url, "Ouverte en plein écran, sans barre d'adresse. Seule cette adresse "
                                                 "peut imprimer les tickets et ouvrir le tiroir.")
        self.imprimante = QComboBox()
        self.imprimante.setEditable(True)
        self.imprimante.addItem("Automatique (USB)", "auto")
        for u in K.imprimantes():
            self.imprimante.addItem(f"USB : {u}", u)
        self.imprimante.addItem("Aucune imprimante", "aucune")
        i = self.imprimante.findData(self.c.get("imprimante", "auto"))
        if i >= 0:
            self.imprimante.setCurrentIndex(i)
        else:
            self.imprimante.setEditText(self.c.get("imprimante", ""))
        ajouter("Imprimante de tickets", self.imprimante, "Imprimante thermique ESC/POS en USB, ou en réseau : "
                                                          "tapez son adresse, ex. 192.168.1.50:9100.")
        self.largeur = QComboBox()
        self.largeur.addItem("80 mm (48 caractères)", 48)
        self.largeur.addItem("58 mm (32 caractères)", 32)
        self.largeur.setCurrentIndex(0 if int(self.c.get("largeur", 48)) > 32 else 1)
        ajouter("Largeur du papier", self.largeur)
        self.tiroir = QCheckBox("Tiroir-caisse branché sur l'imprimante")
        self.tiroir.setChecked(bool(self.c.get("tiroir", True)))
        ajouter("Tiroir", self.tiroir)
        self.rotation = QComboBox()
        for lib, v in (("Normal", "normal"), ("Tourné à droite (90°)", "90"), ("Retourné (180°)", "180"),
                       ("Tourné à gauche (270°)", "270")):
            self.rotation.addItem(lib, v)
        self.rotation.setCurrentIndex(max(0, self.rotation.findData(self.c.get("rotation", "normal"))))
        ajouter("Écran", self.rotation)
        self.pied = QLineEdit(self.c.get("pied", ""))
        ajouter("Bas du ticket d'essai", self.pied)
        self.pin = QLineEdit()
        self.pin.setEchoMode(QLineEdit.EchoMode.Password)
        self.pin.setPlaceholderText("4 à 8 chiffres" + (" (inchangé si vide)" if self.c.get("pin") else ""))
        ajouter("Code administrateur", self.pin, "Demandé pour revenir à ces réglages.")
        defil = QScrollArea()
        defil.setWidgetResizable(True)
        defil.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        defil.setWidget(carte)
        racine.addWidget(defil, 1)

        bas = QHBoxLayout()
        self.msg = QLabel("")
        self.msg.setObjectName("sous")
        self.msg.setWordWrap(True)
        bas.addWidget(self.msg, 1)
        essai = QPushButton("Imprimer un ticket d'essai")
        essai.clicked.connect(self.essai)
        bas.addWidget(essai)
        go = QPushButton("Enregistrer et ouvrir la caisse")
        go.setObjectName("principal")
        go.clicked.connect(self.valider)
        bas.addWidget(go)
        racine.addLayout(bas)

    def valeurs(self):
        c = dict(self.c)
        imp = self.imprimante.currentData() if self.imprimante.currentText() == self.imprimante.itemText(
            self.imprimante.currentIndex()) else self.imprimante.currentText().strip()
        c.update(magasin=self.magasin.text().strip(), mode=self.mode.currentData(), url=self.url.text().strip(),
                 imprimante=imp or "auto", largeur=self.largeur.currentData(), tiroir=self.tiroir.isChecked(),
                 rotation=self.rotation.currentData(), pied=self.pied.text().strip())
        p = self.pin.text().strip()
        if p:
            c["pin"] = K.hacher(p)
        return c

    def essai(self):
        try:
            self.msg.setText("Ticket envoyé à " + K.envoyer(K.ticket_essai(self.valeurs()), self.valeurs()) + ".")
        except OSError as e:
            self.msg.setText(str(e))

    def valider(self):
        c = self.valeurs()
        p = self.pin.text().strip()
        if p and not (p.isdigit() and 4 <= len(p) <= 8):
            return self.msg.setText("Le code administrateur doit faire 4 à 8 chiffres.")
        if c["mode"] == "web" and not K.origine(c["url"]):
            return self.msg.setText("Indiquez l'adresse complète de la caisse (https://…).")
        if not c.get("pin"):
            return self.msg.setText("Choisissez un code administrateur.")
        K.ecrire(c)
        QApplication.instance().exit(0)


def demander_pin():
    c = K.lire()
    if not c.get("pin"):
        return True
    for _ in range(3):
        p, ok = QInputDialog.getText(None, "Réglages de la caisse", "Code administrateur :", QLineEdit.EchoMode.Password)
        if not ok:
            return False
        if K.verifier(p.strip(), c["pin"]):
            return True
    return False


def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(STYLE)
    if "--pin" in sys.argv and not demander_pin():
        return 1
    w = Reglages()
    w.showFullScreen() if "--fenetre" not in sys.argv else w.resize(1024, 768) or w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
