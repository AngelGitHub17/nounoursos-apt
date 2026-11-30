"""Assistant Nounours : une bulle en haut de l'écran (Meta+N) pour demander en français.

Une seule instance par session (QLocalServer), comme le lanceur : lancée cachée à l'ouverture de
session, elle apparaît instantanément. Les demandes connues sont traitées sur place (intentions.py),
le reste part, si elle est installée, à une IA locale (Ollama) : rien ne quitte l'ordinateur.
"""
import subprocess
import sys

from PyQt6.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QGuiApplication, QIcon
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QLabel, QScrollArea,
                             QPushButton, QFrame)

from . import colors, logo_pixmap, DEMO
from . import intentions as I

SERVEUR = "nounoursos-assistant"
LARGEUR = 620


class FilIA(QThread):
    morceau = pyqtSignal(str)
    fini = pyqtSignal(object)

    def __init__(self, historique):
        super().__init__()
        self.historique = list(historique)

    def run(self):
        try:
            self.fini.emit(I.demander_ia(self.historique, self.morceau.emit))
        except Exception as e:  # réseau local coupé, modèle déchargé…
            self.fini.emit(f"L'IA locale ne répond pas ({e.__class__.__name__}).")


class Bulle(QLabel):
    def __init__(self, texte, moi):
        super().__init__(texte)
        self.setWordWrap(True)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self.maxi = int(LARGEUR * 0.78)
        c = colors()
        if moi:
            self.setStyleSheet(f"background: {c['sel']}; color: white; border-radius: 14px; padding: 8px 12px;")
        else:
            self.setStyleSheet(f"background: {c['card']}; color: {c['text']}; border: 1px solid {c['border']}; "
                               "border-radius: 14px; padding: 8px 12px;")
        self.caler()

    def caler(self):
        """Largeur de la bulle = celle du texte (sinon Qt replie les lignes beaucoup trop tôt)."""
        fm = self.fontMetrics()
        large = max((fm.horizontalAdvance(l) for l in self.text().splitlines() or [""]), default=0) + 30
        self.setFixedWidth(min(self.maxi, max(48, large)))

    def setText(self, t):
        super().setText(t)
        if hasattr(self, "maxi"):
            self.caler()


class Assistant(QWidget):
    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint |
                         Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setWindowTitle("Nounours")
        self.historique, self.fil, self.minuteurs = [], None, []
        c = colors()
        self.c = c
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 18)
        v.setSpacing(10)

        haut = QHBoxLayout()
        ours = QLabel()
        ours.setPixmap(logo_pixmap(30))
        haut.addWidget(ours)
        self.champ = QLineEdit()
        self.champ.setPlaceholderText("Demande à Nounours… (ex. « mets le son à 30 % »)")
        self.champ.setStyleSheet(f"QLineEdit {{ border: none; background: transparent; font-size: 16px; "
                                 f"color: {c['text']}; padding: 6px 2px; }}")
        self.champ.returnPressed.connect(self.envoyer)
        haut.addWidget(self.champ, 1)
        self.ia = QLabel("")
        self.ia.setStyleSheet(f"color: {c['sub']}; font-size: 11px;")
        haut.addWidget(self.ia)
        v.addLayout(haut)

        self.zone = QScrollArea()
        self.zone.setWidgetResizable(True)
        self.zone.setFrameShape(QFrame.Shape.NoFrame)
        self.zone.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.zone.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }"
                                "QScrollBar:vertical { width: 6px; background: transparent; margin: 0; }"
                                f"QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 3px; "
                                "min-height: 30px; }"
                                "QScrollBar::add-line, QScrollBar::sub-line { height: 0; }"
                                "QScrollBar::add-page, QScrollBar::sub-page { background: transparent; }")
        self.fil_msgs = QWidget()
        self.msgs = QVBoxLayout(self.fil_msgs)
        self.msgs.setContentsMargins(0, 0, 0, 0)
        self.msgs.setSpacing(8)
        self.msgs.addStretch(1)
        self.zone.setWidget(self.fil_msgs)
        self.zone.hide()
        v.addWidget(self.zone, 1)

        self.puces = QWidget()
        hp = QHBoxLayout(self.puces)
        hp.setContentsMargins(0, 0, 0, 0)
        hp.setSpacing(6)
        for s in I.SUGGESTIONS[:4]:
            b = QPushButton(s)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(f"QPushButton {{ border: 1px solid {c['border']}; border-radius: 12px; padding: 4px 10px; "
                            f"background: {c['card']}; color: {c['text']}; font-size: 12px; }}"
                            f"QPushButton:hover {{ border-color: {c['sel']}; }}")
            b.clicked.connect(lambda _=False, t=s: (self.champ.setText(t), self.envoyer()))
            hp.addWidget(b)
        hp.addStretch(1)
        v.addWidget(self.puces)
        self.setFixedWidth(LARGEUR)
        self.ajuster()

    # --- apparence ---
    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = self.rect().adjusted(6, 6, -6, -6)
        for i in range(6, 0, -1):   # ombre douce
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(0, 0, 0, 7))
            p.drawRoundedRect(r.adjusted(-i, -i + 2, i, i + 2), 22 + i, 22 + i)
        chemin = QPainterPath()
        chemin.addRoundedRect(r.toRectF(), 22, 22)
        fond = QColor(self.c["bg"])
        fond.setAlpha(246)
        p.fillPath(chemin, fond)
        p.setPen(QColor(self.c["border"]))
        p.drawPath(chemin)

    def ajuster(self):
        h = 92 if self.zone.isHidden() else min(520, 120 + self.fil_msgs.sizeHint().height())
        self.setFixedHeight(h)
        ecran = QGuiApplication.screenAt(self.pos()) or QGuiApplication.primaryScreen()
        g = ecran.availableGeometry()
        self.move(g.x() + (g.width() - LARGEUR) // 2, g.y() + int(g.height() * 0.16))

    def montrer(self):
        self.ajuster()
        self.show()
        self.raise_()
        self.activateWindow()
        self.champ.setFocus()
        self.champ.selectAll()
        self.majIA()

    def majIA(self):
        m = I.modeles_ia() if not DEMO else []
        self.ia.setText("IA locale : " + m[0].split(":")[0] if m else "")

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)

    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == e.Type.ActivationChange and not self.isActiveWindow() and not self.fil:
            QTimer.singleShot(150, lambda: not self.isActiveWindow() and self.hide())

    # --- conversation ---
    def bulle(self, texte, moi=False):
        b = Bulle(texte, moi)
        ligne = QHBoxLayout()
        if moi:
            ligne.addStretch(1)
        ligne.addWidget(b)
        if not moi:
            ligne.addStretch(1)
        self.msgs.addLayout(ligne)
        self.zone.show()
        self.puces.hide()
        QTimer.singleShot(0, self.ajuster)
        QTimer.singleShot(30, lambda: self.zone.verticalScrollBar().setValue(self.zone.verticalScrollBar().maximum()))
        return b

    def envoyer(self):
        t = self.champ.text().strip()
        if not t or self.fil:
            return
        self.champ.clear()
        self.bulle(t, moi=True)
        self.historique.append({"role": "user", "content": t})
        r = I.comprendre(t)
        if r.ia:
            if DEMO or not I.reglages().get("ia", True) or not I.modeles_ia():
                self.repondre("Je n'ai pas compris. Je sais régler le son, le Wi-Fi, le thème, ouvrir ou installer "
                              "des applis, lancer un minuteur, calculer… Pour les autres questions, installe l'IA "
                              "locale : Paramètres › Assistant.")
                return
            self.en_cours = self.bulle("…")
            self.texte_ia = ""
            self.fil = FilIA(self.historique)
            self.fil.morceau.connect(self._morceau)
            self.fil.fini.connect(self._fin_ia)
            self.fil.start()
            return
        ok = DEMO or I.executer(r)
        if r.minuteur:
            self.minuteur(r.minuteur)
        self.repondre(r.texte if ok else r.texte + " (outil absent sur ce système)")

    def repondre(self, texte):
        self.bulle(texte)
        self.historique.append({"role": "assistant", "content": texte})

    def _morceau(self, bout):
        self.texte_ia += bout
        self.en_cours.setText(self.texte_ia)
        QTimer.singleShot(0, self.ajuster)

    def _fin_ia(self, texte):
        self.fil = None
        texte = texte if isinstance(texte, str) and texte.strip() else "Je n'ai pas de réponse."
        self.en_cours.setText(texte.strip())
        self.historique.append({"role": "assistant", "content": texte.strip()})
        self.ajuster()

    def minuteur(self, secondes):
        t = QTimer(self)
        t.setSingleShot(True)
        t.timeout.connect(lambda: subprocess.Popen(
            ["notify-send", "-a", "Nounours", "-u", "critical", "-i", "chronometer", "Minuteur terminé",
             f"Les {I._duree(secondes)} sont écoulées."], start_new_session=True))
        t.timeout.connect(lambda: subprocess.Popen(
            ["sh", "-c", "pw-play /usr/share/sounds/nounoursos/stereo/alarm-clock-elapsed.oga 2>/dev/null || "
                         "pw-play /usr/share/sounds/freedesktop/stereo/alarm-clock-elapsed.oga"],
            start_new_session=True))
        t.start(secondes * 1000)
        self.minuteurs.append(t)


def main():
    cache = "--cache" in sys.argv
    sonde = QLocalSocket()
    sonde.connectToServer(SERVEUR)
    if sonde.waitForConnected(300):
        if not cache:
            sonde.write(b"montrer")
            sonde.flush()
            sonde.waitForBytesWritten(300)
        return 0
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)     # les minuteurs continuent fenêtre fermée
    app.setDesktopFileName("nounoursos-assistant")
    app.setWindowIcon(QIcon.fromTheme("nounoursos-assistant"))
    w = Assistant()
    QLocalServer.removeServer(SERVEUR)
    serveur = QLocalServer()
    serveur.listen(SERVEUR)

    def connexion():
        s = serveur.nextPendingConnection()
        s.readyRead.connect(lambda: s.readAll() and (w.hide() if w.isVisible() and w.isActiveWindow()
                                                      else w.montrer()))
    serveur.newConnection.connect(connexion)
    if not cache:
        QTimer.singleShot(0, w.montrer)
    return app.exec()
