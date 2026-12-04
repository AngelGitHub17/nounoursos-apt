"""Écran de veille NounoursOS.

Trois styles (Paramètres › Écrans et son › Écran de veille, fichier veille.conf) :
  - photos  : les fonds d'écran NounoursOS (ou un dossier de photos) en fondu lent,
              avec un léger zoom ; l'heure et la date en bas à gauche ;
  - horloge : l'heure en grand sur fond noir, qui se déplace doucement (pas de marquage) ;
  - noir    : écran noir.
Rendu en Qt Quick (carte graphique). Toute touche, clic ou mouvement de souris le ferme.

Options : --auto (lancé par l'inactivité : ne démarre pas si une vidéo ou un jeu bloque
la veille), --fenetre (aperçu dans une fenêtre), --style photos|horloge|noir (aperçu).
"""
import glob
import os
import random
import subprocess
import sys
import time

from PyQt6.QtCore import Qt, QUrl, QSize
from PyQt6.QtGui import QGuiApplication, QCursor, QColor
from PyQt6.QtQuick import QQuickView

from . import read_conf

DEFAUTS = {"active": "true", "delai": "5", "style": "photos", "source": "fonds", "dossier": "", "heure": "true"}
FONDS = "/usr/share/wallpapers"
EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp")

QML = os.path.join(os.path.dirname(os.path.abspath(__file__)), "veille.qml")


def _meilleure(dossier_fond, largeur):
    """Image d'un fond KDE (dossier contents/images) la plus proche de la largeur de l'écran."""
    fichiers = [f for f in glob.glob(os.path.join(dossier_fond, "contents", "images", "*"))
                if f.lower().endswith(EXTENSIONS)]

    def largeur_de(f):
        try:
            return int(os.path.basename(f).split("x")[0])
        except ValueError:
            return 0
    if not fichiers:
        return None
    assez = [f for f in fichiers if largeur_de(f) >= largeur]
    return min(assez, key=largeur_de) if assez else max(fichiers, key=largeur_de)


def images(conf, largeur=1920):
    """Liste des images à montrer, mélangée."""
    res = []
    if conf.get("source") in ("images", "dossier"):
        dossier = conf.get("dossier") if conf.get("source") == "dossier" else None
        if not dossier:
            try:
                dossier = subprocess.run(["xdg-user-dir", "PICTURES"], capture_output=True, text=True,
                                         timeout=3).stdout.strip()
            except (OSError, subprocess.TimeoutExpired):
                dossier = os.path.expanduser("~/Images")
        for racine, dossiers, fichiers in os.walk(dossier or os.path.expanduser("~/Images")):
            dossiers[:] = [d for d in dossiers if not d.startswith(".")]
            for f in fichiers:
                if f.lower().endswith(EXTENSIONS):
                    chemin = os.path.join(racine, f)
                    try:
                        if os.path.getsize(chemin) > 80_000:      # ni icônes ni miniatures
                            res.append(chemin)
                    except OSError:
                        pass
            if len(res) > 2000:
                break
    if len(res) < 3:                                   # dossier vide : les fonds NounoursOS
        racine = os.environ.get("NOUNOURSOS_ROOT", "")
        for d in sorted(glob.glob(os.path.join(racine + FONDS, "NounoursOS*"))):
            if "Contraste" in d:                        # fond noir du thème Contraste : rien à montrer
                continue
            f = _meilleure(d, largeur)
            if f:
                res.append(f)
    random.shuffle(res)
    return [QUrl.fromLocalFile(f).toString() for f in res]


class Vue(QQuickView):
    """Une fenêtre de veille par écran ; le moindre geste ferme toutes les fenêtres."""

    def __init__(self, app):
        super().__init__()
        self.app = app
        self._souris = None
        self._debut = time.time()
        self.setColor(QColor("black"))
        self.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        self.setTitle("Écran de veille NounoursOS")
        self.setCursor(QCursor(Qt.CursorShape.BlankCursor))

    def _quitter(self):
        if time.time() - self._debut > 1.0:            # pas pendant la première seconde
            self.app.quit()

    def keyPressEvent(self, e):
        self._quitter()

    def mousePressEvent(self, e):
        self._quitter()

    def wheelEvent(self, e):
        self._quitter()

    def mouseMoveEvent(self, e):
        pos = e.position()
        if self._souris is None:
            self._souris = pos
        elif (pos - self._souris).manhattanLength() > 12:
            self._quitter()


def inhibee():
    """Une appli (vidéo, jeu, présentation) empêche-t-elle la veille ?"""
    try:
        out = subprocess.run(["gdbus", "call", "--session", "--dest", "org.freedesktop.PowerManagement",
                              "--object-path", "/org/freedesktop/PowerManagement/Inhibit",
                              "--method", "org.freedesktop.PowerManagement.Inhibit.HasInhibit"],
                             capture_output=True, text=True, timeout=3).stdout
        return "true" in out
    except Exception:
        return False


def main(argv=None):
    argv = argv if argv is not None else sys.argv[1:]
    conf = dict(DEFAUTS)
    conf.update(read_conf("veille.conf", DEFAUTS))
    if "--auto" in argv and (conf.get("active") != "true" or inhibee()):
        return 0
    if "--style" in argv:
        i = argv.index("--style")
        if i + 1 < len(argv):
            conf["style"] = argv[i + 1]
    app = QGuiApplication(sys.argv)
    app.setApplicationName("nounoursos-veille")
    app.setDesktopFileName("nounoursos-veille")
    ecrans = QGuiApplication.screens()
    fenetre = "--fenetre" in argv
    if fenetre:
        ecrans = ecrans[:1]
    plus_large = max((e.geometry().width() * e.devicePixelRatio() for e in ecrans), default=1920)
    liste = images(conf, int(plus_large)) if conf.get("style") == "photos" else []
    vues = []
    for n, ecran in enumerate(ecrans):
        v = Vue(app)
        v.setInitialProperties({"images": liste, "style": conf.get("style", "photos"),
                                "heure": conf.get("heure", "true") == "true",
                                # chaque écran commence à une image différente
                                "depart": (n * 3) % max(1, len(liste))})
        v.setSource(QUrl.fromLocalFile(QML))
        if v.status() == QQuickView.Status.Error:
            for err in v.errors():
                print(err.toString(), file=sys.stderr)
            return 1
        if fenetre:
            v.resize(QSize(1280, 720))
            v.show()
        else:
            v.setFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
            v.setScreen(ecran)
            v.setGeometry(ecran.geometry())
            v.showFullScreen()
        vues.append(v)
    return app.exec()
