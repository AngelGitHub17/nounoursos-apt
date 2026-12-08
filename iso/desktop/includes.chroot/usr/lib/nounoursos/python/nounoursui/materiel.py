"""Tester mon matériel : écran (pixels morts), clavier, haut-parleurs, micro et webcam.

Utile après un achat d'occasion, avant de rendre un ordinateur, ou quand « ça ne marche pas ».
Rien n'est envoyé ni enregistré : l'enregistrement du micro reste dans un fichier temporaire.
"""
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

from PyQt6.QtCore import Qt, QTimer, QRectF
from PyQt6.QtGui import QColor, QPainter, QFont, QLinearGradient, QIcon
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QStackedWidget, QProgressBar,
                             QPushButton, QButtonGroup)

from . import stylesheet, label, button

TMP = tempfile.gettempdir()

# --- Son ----------------------------------------------------------------------------------------


def ton(chemin, cote, duree=0.9, freq=523.25):
    """WAV stéréo : un accord doux à gauche, à droite ou des deux côtés (cote ∈ g, d, gd)."""
    n = int(44100 * duree)
    with wave.open(chemin, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(44100)
        trames = bytearray()
        for i in range(n):
            t = i / 44100
            enveloppe = min(1, t / 0.02) * min(1, (duree - t) / 0.25)
            v = 0.32 * enveloppe * (math.sin(2 * math.pi * freq * t) + 0.5 * math.sin(2 * math.pi * freq * 1.5 * t))
            e = int(max(-1, min(1, v)) * 32767)
            trames += struct.pack("<hh", e if "g" in cote else 0, e if "d" in cote else 0)
        w.writeframes(bytes(trames))
    return chemin


def jouer(chemin):
    for lecteur in ("pw-play", "paplay", "aplay"):
        if shutil.which(lecteur):
            return subprocess.Popen([lecteur, chemin], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return None


# --- Écran ---------------------------------------------------------------------------------------

COULEURS = [("Noir", "#000000"), ("Blanc", "#FFFFFF"), ("Rouge", "#FF0000"), ("Vert", "#00FF00"),
            ("Bleu", "#0000FF"), ("Gris", "#808080"), ("Dégradé", None)]


class PleinEcran(QWidget):
    """Couleurs unies en plein écran : un clic ou Espace passe à la suivante, Échap quitte."""

    def __init__(self):
        super().__init__()
        self.i = 0
        self.aide = True
        self.setCursor(Qt.CursorShape.BlankCursor)
        QTimer.singleShot(2500, self._cacher_aide)

    def _cacher_aide(self):
        self.aide = False
        self.update()

    def suivante(self):
        self.i += 1
        if self.i >= len(COULEURS):
            self.close()
        self.update()

    def mousePressEvent(self, e):
        self.suivante()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.close()
        elif e.key() in (Qt.Key.Key_Space, Qt.Key.Key_Right, Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.suivante()
        elif e.key() == Qt.Key.Key_Left:
            self.i = max(0, self.i - 1)
            self.update()

    def paintEvent(self, _e):
        p = QPainter(self)
        nom, c = COULEURS[min(self.i, len(COULEURS) - 1)]
        if c:
            p.fillRect(self.rect(), QColor(c))
        else:
            g = QLinearGradient(0, 0, self.width(), 0)
            g.setColorAt(0, QColor("#000000"))
            g.setColorAt(1, QColor("#FFFFFF"))
            p.fillRect(self.rect(), g)
        if self.aide:
            p.setPen(QColor("#808080"))
            f = QFont("Inter", 16)
            p.setFont(f)
            p.drawText(self.rect(), Qt.AlignmentFlag.AlignCenter,
                       f"{nom} — cherchez un point d'une autre couleur.\nClic ou Espace : couleur suivante · Échap : quitter")


# --- Clavier ------------------------------------------------------------------------------------

K = Qt.Key
SPECIALES = {K.Key_Escape: "Échap", K.Key_Tab: "Tab", K.Key_CapsLock: "Verr. maj", K.Key_Shift: "Maj",
             K.Key_Control: "Ctrl", K.Key_Alt: "Alt", K.Key_AltGr: "AltGr", K.Key_Meta: "Meta", K.Key_Super_L: "Meta",
             K.Key_Space: "Espace", K.Key_Return: "Entrée", K.Key_Enter: "Entrée", K.Key_Backspace: "Retour",
             K.Key_Left: "←", K.Key_Right: "→", K.Key_Up: "↑", K.Key_Down: "↓", K.Key_Menu: "Menu",
             K.Key_Delete: "Suppr", K.Key_Insert: "Inser", K.Key_Home: "Début", K.Key_End: "Fin",
             K.Key_PageUp: "Pg préc", K.Key_PageDown: "Pg suiv", K.Key_Print: "Impr"}
for _n in range(1, 13):
    SPECIALES[getattr(K, f"Key_F{_n}")] = f"F{_n}"
SPECIALES_N = {int(k.value): v for k, v in SPECIALES.items()}
# (libellé affiché, largeur relative, caractères qui allument la touche)
RANGEES = [
    [("Échap", 1.0, "")] + [(f"F{n}", 1.0, "") for n in range(1, 13)] + [("Suppr", 1.0, "")],
    [("²", 1, "²"), ("& 1", 1, "&1"), ("é 2", 1, "é2~"), ('" 3', 1, '"3#'), ("' 4", 1, "'4{"), ("( 5", 1, "(5["),
     ("- 6", 1, "-6|"), ("è 7", 1, "è7`"), ("_ 8", 1, "_8\\"), ("ç 9", 1, "ç9^"), ("à 0", 1, "à0@"),
     (") °", 1, ")°]"), ("= +", 1, "=+}"), ("Retour", 2.0, "")],
    [("Tab", 1.5, "")] + [(c, 1, c.lower() + c) for c in "AZERTYUIOP"] + [("^ ¨", 1, "^¨"), ("$ £", 1, "$£¤"),
                                                                          ("Entrée", 1.5, "")],
    [("Verr. maj", 1.8, "")] + [(c, 1, c.lower() + c) for c in "QSDFGHJKLM"] + [("ù %", 1, "ù%"), ("* µ", 1, "*µ"),
                                                                              ("", 1.2, "")],
    [("Maj", 1.3, ""), ("< >", 1, "<>")] + [(c, 1, c.lower() + c) for c in "WXCVBN"] +
    [(", ?", 1, ",?"), ("; .", 1, ";."), (": /", 1, ":/"), ("! §", 1, "!§"), ("Maj", 2.7, "")],
    [("Ctrl", 1.4, ""), ("Meta", 1.2, ""), ("Alt", 1.2, ""), ("Espace", 6.2, " "), ("AltGr", 1.2, ""),
     ("Menu", 1.0, ""), ("Ctrl", 1.4, ""), ("←", 1, ""), ("↑", 1, ""), ("↓", 1, ""), ("→", 1, "")],
]


class Clavier(QWidget):
    def __init__(self):
        super().__init__()
        self.allumees = set()
        self.derniere = ""
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(620, 250)

    def appuyer(self, e):
        k = e.key()
        nom = SPECIALES_N.get(int(k))
        if nom is None:
            t = e.text()
            for rang in RANGEES:
                for lib, _l, car in rang:
                    if t and t in car:
                        nom = lib
                        break
                if nom:
                    break
        if nom:
            self.allumees.add(nom)
            self.derniere = nom
            self.update()
        return nom

    def keyPressEvent(self, e):
        self.appuyer(e)

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        largeur = max(sum(l for _n, l, _c in r) for r in RANGEES)
        unite = (self.width() - 4) / largeur
        h = min(unite, (self.height() - 4) / len(RANGEES))
        f = QFont("Inter", max(7, int(h * 0.2)))
        p.setFont(f)
        for y, rang in enumerate(RANGEES):
            x = 2.0
            for lib, l, _c in rang:
                r = QRectF(x + 2, 2 + y * h + 2, l * unite - 4, h - 4)
                on = lib in self.allumees
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(QColor("#D98A3F") if on else pal.color(pal.ColorRole.Base))
                p.drawRoundedRect(r, 6, 6)
                p.setPen(QColor("#FFFFFF") if on else pal.color(pal.ColorRole.Text))
                p.drawText(r, Qt.AlignmentFlag.AlignCenter, lib)
                x += l * unite


# --- Fenêtre ------------------------------------------------------------------------------------


class Testeur(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Tester mon matériel")
        self.setWindowIcon(QIcon.fromTheme("nounoursos-app-materiel"))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 20)
        lay.setSpacing(12)
        onglets = QHBoxLayout()
        self.pile = QStackedWidget()
        groupe = QButtonGroup(self)
        for i, (nom, fab) in enumerate((("Écran", self._ecran), ("Clavier", self._clavier), ("Son", self._son),
                                        ("Micro", self._micro), ("Webcam", self._webcam))):
            b = QPushButton(nom)
            b.setCheckable(True)
            b.setChecked(i == 0)
            groupe.addButton(b, i)
            onglets.addWidget(b)
            self.pile.addWidget(fab())
        onglets.addStretch()
        groupe.idClicked.connect(self._aller)
        lay.addLayout(onglets)
        lay.addWidget(self.pile, 1)
        self.resize(760, 520)

    def _aller(self, i):
        self.pile.setCurrentIndex(i)
        w = self.pile.currentWidget()
        if getattr(w, "focus", None):
            w.focus.setFocus()
        if i != 3 and getattr(self, "_source", None):
            self._micro_arreter()
        if i != 4 and getattr(self, "_camera", None):
            self._camera.stop()

    def _page(self, titre, texte):
        w = QWidget()
        l = QVBoxLayout(w)
        l.setContentsMargins(0, 8, 0, 0)
        t = label(titre)
        t.setStyleSheet("font-size: 14pt; font-weight: 600;")
        l.addWidget(t)
        l.addWidget(label(texte, "sub", wrap=True))
        return w, l

    def _ecran(self):
        w, l = self._page("Écran", "L'écran affiche des couleurs unies, l'une après l'autre. Sur chacune, cherchez "
                                   "un point qui reste d'une autre couleur (pixel mort ou bloqué), une zone plus "
                                   "sombre ou une teinte inégale.")
        r = QHBoxLayout()
        r.addWidget(button("Commencer", "primary", self._plein_ecran))
        r.addStretch()
        l.addLayout(r)
        l.addStretch()
        return w

    def _plein_ecran(self):
        self._pe = PleinEcran()
        self._pe.showFullScreen()

    def _clavier(self):
        w, l = self._page("Clavier", "Appuyez sur chaque touche : elle s'allume si elle fonctionne. Certaines "
                                     "(Meta, Impr) peuvent être prises par le bureau.")
        self.clavier = Clavier()
        l.addWidget(self.clavier, 1)
        bas = QHBoxLayout()
        self.cl_info = label("", "sub")
        bas.addWidget(self.cl_info)
        bas.addStretch()
        bas.addWidget(button("Effacer", None, lambda: (self.clavier.allumees.clear(), self.clavier.update())))
        l.addLayout(bas)
        w.focus = self.clavier
        return w

    def _son(self):
        w, l = self._page("Haut-parleurs", "Un son court, d'un côté puis de l'autre : vérifiez qu'il vient du bon "
                                           "haut-parleur, sans grésillement.")
        r = QHBoxLayout()
        for nom, cote in (("Gauche", "g"), ("Les deux", "gd"), ("Droite", "d")):
            r.addWidget(button(nom, "primary" if cote == "gd" else None,
                               lambda _=False, c=cote: jouer(ton(os.path.join(TMP, f"nounoursos-son-{c}.wav"), c))))
        r.addStretch()
        l.addLayout(r)
        l.addStretch()
        return w

    def _micro(self):
        w, l = self._page("Micro", "Parlez : la barre doit bouger. « Enregistrer 3 secondes » puis réécoutez pour "
                                   "vérifier la qualité.")
        self.niveau = QProgressBar()
        self.niveau.setRange(0, 100)
        self.niveau.setTextVisible(False)
        l.addWidget(self.niveau)
        self.mi_info = label("", "sub", wrap=True)
        r = QHBoxLayout()
        self.mi_btn = button("Écouter le micro", "primary", self._micro_basculer)
        r.addWidget(self.mi_btn)
        r.addWidget(button("Enregistrer 3 secondes", None, self._micro_enregistrer))
        r.addStretch()
        l.addLayout(r)
        l.addWidget(self.mi_info)
        l.addStretch()
        return w

    def _micro_basculer(self):
        if getattr(self, "_source", None):
            return self._micro_arreter()
        try:
            from PyQt6.QtMultimedia import QAudioSource, QAudioFormat, QMediaDevices
        except ImportError:
            return self.mi_info.setText("Module multimédia de Qt absent (python3-pyqt6.qtmultimedia).")
        dev = QMediaDevices.defaultAudioInput()
        if dev.isNull():
            return self.mi_info.setText("Aucun micro détecté.")
        fmt = QAudioFormat()
        fmt.setSampleRate(16000)
        fmt.setChannelCount(1)
        fmt.setSampleFormat(QAudioFormat.SampleFormat.Int16)
        self._source = QAudioSource(dev, fmt, self)
        self._flux = self._source.start()
        self._flux.readyRead.connect(self._micro_lire)
        self.mi_btn.setText("Arrêter")
        self.mi_info.setText("Micro : " + dev.description())

    def _micro_lire(self):
        data = bytes(self._flux.readAll())
        if len(data) < 2:
            return
        n = len(data) // 2
        ech = struct.unpack(f"<{n}h", data[:n * 2])
        rms = math.sqrt(sum(x * x for x in ech) / n) / 32768
        self.niveau.setValue(min(100, int(max(0, 20 * math.log10(rms + 1e-6) + 60) * 100 / 60)))

    def _micro_arreter(self):
        if getattr(self, "_source", None):
            self._source.stop()
            self._source = None
        self.niveau.setValue(0)
        self.mi_btn.setText("Écouter le micro")

    def _micro_enregistrer(self):
        if not shutil.which("pw-record"):
            return self.mi_info.setText("pw-record absent : l'enregistrement n'est pas possible.")
        f = os.path.join(TMP, "nounoursos-micro.wav")
        self.mi_info.setText("Enregistrement… parlez maintenant.")
        p = subprocess.Popen(["pw-record", "--channels", "1", f], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

        def fin():
            p.terminate()
            p.wait(timeout=5)
            self.mi_info.setText("Lecture de l'enregistrement…")
            jouer(f)
        QTimer.singleShot(3000, fin)

    def _webcam(self):
        w, l = self._page("Webcam", "L'image de la webcam s'affiche ici. Rien n'est enregistré.")
        self.wc_zone = QVBoxLayout()
        l.addLayout(self.wc_zone, 1)
        r = QHBoxLayout()
        r.addWidget(button("Allumer la webcam", "primary", self._webcam_allumer))
        r.addStretch()
        l.addLayout(r)
        self.wc_info = label("", "sub", wrap=True)
        l.addWidget(self.wc_info)
        return w

    def _webcam_allumer(self):
        try:
            from PyQt6.QtMultimedia import QCamera, QMediaCaptureSession, QMediaDevices
            from PyQt6.QtMultimediaWidgets import QVideoWidget
        except ImportError:
            return self.wc_info.setText("Module multimédia de Qt absent (python3-pyqt6.qtmultimedia).")
        cams = QMediaDevices.videoInputs()
        if not cams:
            return self.wc_info.setText("Aucune webcam détectée. Si elle a un cache ou une touche (souvent F8 ou "
                                        "F10 sur les portables), vérifiez qu'elle est ouverte.")
        if not getattr(self, "_video", None):
            self._video = QVideoWidget()
            self._video.setMinimumHeight(260)
            self.wc_zone.addWidget(self._video)
            self._session = QMediaCaptureSession()
            self._session.setVideoOutput(self._video)
        self._camera = QCamera(cams[0])
        self._session.setCamera(self._camera)
        self._camera.errorOccurred.connect(lambda _e, t: self.wc_info.setText("Webcam : " + t))
        self._camera.start()
        self.wc_info.setText(cams[0].description())

    def closeEvent(self, e):
        self._micro_arreter()
        if getattr(self, "_camera", None):
            self._camera.stop()
        super().closeEvent(e)


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("nounoursos-materiel")
    app.setApplicationDisplayName("Tester mon matériel")
    app.setDesktopFileName("nounoursos-materiel")
    app.setStyleSheet(stylesheet(scoped=True))
    w = Testeur()
    w.show()
    return app.exec()
