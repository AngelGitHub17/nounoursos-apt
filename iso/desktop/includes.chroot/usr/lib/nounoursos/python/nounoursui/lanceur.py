"""Lanceur NounoursOS : toutes les applis en plein écran (façon Launchpad).

Une seule instance par session (QLocalServer) : lancée cachée à l'ouverture de session, elle
s'affiche instantanément au clic sur le dock ou avec Meta+A. Tapez pour chercher, Entrée ouvre
la première appli, Échap ferme. Les applis les plus utilisées sont en tête.
"""
import configparser
import glob
import json
import os
import subprocess
import sys

from PyQt6.QtCore import Qt, QSize, QTimer
from PyQt6.QtGui import QIcon, QColor, QPainter, QKeySequence, QShortcut
from PyQt6.QtNetwork import QLocalServer, QLocalSocket
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit, QListWidget,
                             QListWidgetItem, QPushButton, QListView, QLabel)

CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos",
                      "lanceur.json")
SERVEUR = f"nounoursos-lanceur-{os.getuid()}"
CATEGORIES = [
    ("Tout", None), ("Internet", {"Network", "WebBrowser", "Email", "Chat"}),
    ("Bureautique", {"Office", "WordProcessor", "Spreadsheet", "Presentation"}),
    ("Graphisme", {"Graphics", "Photography"}), ("Multimédia", {"AudioVideo", "Audio", "Video"}),
    ("Jeux", {"Game"}), ("Développement", {"Development"}), ("Accessoires", {"Utility"}),
    ("Système", {"System", "Settings"}),
]


def dossiers():
    base = [os.path.expanduser("~/.local/share/applications"), "/usr/local/share/applications",
            "/usr/share/applications", "/var/lib/flatpak/exports/share/applications",
            os.path.expanduser("~/.local/share/flatpak/exports/share/applications")]
    for d in os.environ.get("XDG_DATA_DIRS", "").split(":"):
        if d:
            base.append(os.path.join(d, "applications"))
    vus, out = set(), []
    for d in base:
        if d not in vus and os.path.isdir(d):
            vus.add(d)
            out.append(d)
    return out


def applis():
    """[{id, nom, icone, categories, chemin, mots}] sans les entrées cachées."""
    vus, out = set(), []
    for d in dossiers():
        for f in sorted(glob.glob(os.path.join(d, "**", "*.desktop"), recursive=True)):
            ident = os.path.relpath(f, d).replace("/", "-")
            if ident in vus:
                continue
            vus.add(ident)
            c = configparser.RawConfigParser(strict=False, interpolation=None)
            c.optionxform = str
            try:
                c.read(f, encoding="utf-8")
                e = c["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            if e.get("Type") != "Application" or e.get("NoDisplay") == "true" or e.get("Hidden") == "true":
                continue
            bureau = os.environ.get("XDG_CURRENT_DESKTOP", "KDE").split(":")
            if e.get("OnlyShowIn") and not set(e["OnlyShowIn"].strip(";").split(";")) & set(bureau):
                continue
            if e.get("NotShowIn") and set(e["NotShowIn"].strip(";").split(";")) & set(bureau):
                continue
            nom = e.get("Name[fr]") or e.get("Name") or ident
            out.append({"id": ident, "nom": nom, "icone": e.get("Icon", "application-x-executable"),
                        "categories": set(e.get("Categories", "").strip(";").split(";")), "chemin": f,
                        "mots": " ".join([nom, e.get("GenericName[fr]", e.get("GenericName", "")),
                                          e.get("Keywords[fr]", e.get("Keywords", "")), e.get("Comment[fr]", "")]).lower()})
    return out


def lire_usage():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f).get("usage", {})
    except (OSError, ValueError):
        return {}


def compter(ident):
    u = lire_usage()
    u[ident] = u.get(ident, 0) + 1
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump({"usage": u}, f)


def sans_accents(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


class Lanceur(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Lanceur NounoursOS")
        self.setWindowFlags(Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.liste_applis = []
        self.categorie = None
        v = QVBoxLayout(self)
        v.setContentsMargins(80, 60, 80, 40)
        v.setSpacing(18)
        self.recherche = QLineEdit()
        self.recherche.setPlaceholderText("Rechercher une appli")
        self.recherche.setFixedWidth(420)
        self.recherche.setStyleSheet("QLineEdit{background:rgba(255,255,255,.14);color:white;border:1px solid "
                                     "rgba(255,255,255,.25);border-radius:12px;padding:9px 14px;font-size:15px}")
        self.recherche.textChanged.connect(self.remplir)
        self.recherche.returnPressed.connect(self.lancer_premier)
        h = QHBoxLayout()
        h.addStretch()
        h.addWidget(self.recherche)
        h.addStretch()
        v.addLayout(h)
        self.boutons = QHBoxLayout()
        self.boutons.addStretch()
        for nom, cats in CATEGORIES:
            b = QPushButton(nom)
            b.setCheckable(True)
            b.setChecked(cats is None)
            b.setAutoExclusive(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet("QPushButton{color:rgba(255,255,255,.8);background:transparent;border:none;"
                            "padding:6px 12px;border-radius:14px;font-size:14px}"
                            "QPushButton:checked{background:#F5B862;color:#1B1329;font-weight:600}")
            b.clicked.connect(lambda _=False, cats=cats: self.choisir(cats))
            self.boutons.addWidget(b)
        self.boutons.addStretch()
        v.addLayout(self.boutons)
        self.grille = QListWidget()
        self.grille.setViewMode(QListView.ViewMode.IconMode)
        self.grille.setResizeMode(QListView.ResizeMode.Adjust)
        self.grille.setMovement(QListView.Movement.Static)
        self.grille.setUniformItemSizes(True)
        self.grille.setIconSize(QSize(72, 72))
        self.grille.setGridSize(QSize(150, 132))
        self.grille.setWordWrap(True)
        self.grille.setFrameShape(QListWidget.Shape.NoFrame)
        self.grille.setVerticalScrollMode(QListView.ScrollMode.ScrollPerPixel)
        self.grille.setStyleSheet("QListWidget{background:transparent;color:white;font-size:13px}"
                                  "QListWidget::item{border-radius:14px;padding:6px}"
                                  "QListWidget::item:hover{background:rgba(255,255,255,.10)}"
                                  "QListWidget::item:selected{background:rgba(245,184,98,.30);color:white}")
        self.grille.itemActivated.connect(self.lancer)
        self.grille.itemClicked.connect(self.lancer)
        v.addWidget(self.grille, 1)
        self.vide = QLabel("Aucune appli trouvée")
        self.vide.setStyleSheet("color:rgba(255,255,255,.6);font-size:15px")
        self.vide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vide.hide()
        v.addWidget(self.vide)
        QShortcut(QKeySequence("Escape"), self, activated=self.fermer)
        self.recharger()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(27, 19, 41, 225))

    def mousePressEvent(self, e):          # clic dans le vide : fermer
        if e.button() == Qt.MouseButton.LeftButton:
            self.fermer()

    def recharger(self):
        self.liste_applis = applis()
        self.remplir()

    def choisir(self, cats):
        self.categorie = cats
        self.remplir()

    def remplir(self, *_):
        q = sans_accents(self.recherche.text().strip())
        usage = lire_usage()
        a = [x for x in self.liste_applis
             if (not q and (self.categorie is None or x["categories"] & self.categorie))
             or (q and q in sans_accents(x["mots"]))]
        if q:
            a.sort(key=lambda x: (not sans_accents(x["nom"]).startswith(q), -usage.get(x["id"], 0), x["nom"].lower()))
        else:
            a.sort(key=lambda x: (-min(usage.get(x["id"], 0), 1) if self.categorie is None else 0,
                                  -usage.get(x["id"], 0) if self.categorie is None else 0, x["nom"].lower()))
        self.grille.clear()
        for x in a:
            it = QListWidgetItem(QIcon.fromTheme(x["icone"], QIcon(x["icone"]) if x["icone"].startswith("/")
                                                 else QIcon.fromTheme("application-x-executable")), x["nom"])
            it.setData(Qt.ItemDataRole.UserRole, x)
            it.setSizeHint(QSize(150, 132))
            it.setTextAlignment(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop)
            self.grille.addItem(it)
        self.vide.setVisible(not a)
        if a and q:
            self.grille.setCurrentRow(0)

    def lancer_premier(self):
        it = self.grille.currentItem() or self.grille.item(0)
        if it:
            self.lancer(it)

    def lancer(self, it):
        x = it.data(Qt.ItemDataRole.UserRole)
        compter(x["id"])
        subprocess.Popen(["kioclient", "exec", x["chemin"]], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.fermer()

    def montrer(self):
        if self.isVisible():
            self.fermer()
            return
        self.recherche.clear()
        self.recharger()
        self.showFullScreen()
        self.raise_()
        self.activateWindow()
        self.recherche.setFocus()

    def fermer(self):
        self.hide()

    def keyPressEvent(self, e):           # taper directement = chercher
        if e.text() and e.text().isprintable() and not self.recherche.hasFocus():
            self.recherche.setFocus()
            self.recherche.setText(self.recherche.text() + e.text())
            return
        super().keyPressEvent(e)


def main():
    cache = "--cache" in sys.argv
    sonde = QLocalSocket()
    sonde.connectToServer(SERVEUR)
    if sonde.waitForConnected(300):        # déjà lancé : on demande de s'afficher
        if not cache:
            sonde.write(b"montrer")
            sonde.flush()
            sonde.waitForBytesWritten(300)
        return 0
    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)
    app.setDesktopFileName("nounoursos-lanceur")
    w = Lanceur()
    QLocalServer.removeServer(SERVEUR)
    serveur = QLocalServer()
    serveur.listen(SERVEUR)

    def connexion():
        s = serveur.nextPendingConnection()
        s.readyRead.connect(lambda: s.readAll() and w.montrer())
    serveur.newConnection.connect(connexion)
    if not cache:
        QTimer.singleShot(0, w.montrer)
    return app.exec()
