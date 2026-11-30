"""Fenêtre du Studio créateur (aperçu, début/fin, titre, format, export)."""
import os
import shutil
import subprocess
import sys

from PyQt6.QtCore import Qt, QUrl, QProcess, QTimer
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QSlider, QLineEdit,
                             QComboBox, QCheckBox, QFileDialog, QProgressBar, QFrame, QSizePolicy)

from . import stylesheet, button, label, colors, DEMO
from . import studio as S

try:
    from PyQt6.QtMultimedia import QMediaPlayer, QAudioOutput
    from PyQt6.QtMultimediaWidgets import QVideoWidget
except ImportError:          # python3-pyqt6.qtmultimedia absent : pas d'aperçu, le reste fonctionne
    QMediaPlayer = None

VIDEOS = "Vidéos (*.mp4 *.mkv *.mov *.webm *.avi *.flv *.ts *.m4v)"


class Studio(QWidget):
    def __init__(self, fichier=None):
        super().__init__()
        self.setWindowTitle("Studio créateur")
        self.setWindowIcon(QIcon.fromTheme("nounoursos-studio", QIcon.fromTheme("video-x-generic")))
        self.resize(1080, 760)
        self.setAcceptDrops(True)
        self.source, self.infos, self.debut, self.fin, self.logo, self.proc = None, {}, 0.0, None, None, None
        c = colors()
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 18, 22, 18)
        v.setSpacing(12)

        haut = QHBoxLayout()
        haut.addWidget(label("Studio créateur", "title"))
        haut.addStretch(1)
        haut.addWidget(button("Enregistrer l'écran", None, self.enregistrer))
        if shutil.which("obs") or DEMO:
            haut.addWidget(button("Ouvrir OBS", None, lambda: subprocess.Popen(["obs"], start_new_session=True)))
        haut.addWidget(button("Ouvrir une vidéo…", "primary", self.ouvrir))
        v.addLayout(haut)

        # Aperçu
        self.cadre = QFrame()
        self.cadre.setStyleSheet(f"QFrame {{ background: #0E0A16; border-radius: 14px; }}")
        self.cadre.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        cv = QVBoxLayout(self.cadre)
        cv.setContentsMargins(0, 0, 0, 0)
        self.vide = QLabel("Glissez une vidéo ici ou cliquez sur « Ouvrir une vidéo… »\n"
                           "(un enregistrement OBS, une capture d'écran, un extrait de live…)")
        self.vide.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.vide.setStyleSheet("color: #B9AEC9; font-size: 14px;")
        cv.addWidget(self.vide)
        self.lecteur = None
        if QMediaPlayer:
            self.ecran = QVideoWidget()
            self.ecran.hide()
            cv.addWidget(self.ecran)
            self.lecteur = QMediaPlayer(self)
            self.son = QAudioOutput(self)
            self.lecteur.setAudioOutput(self.son)
            self.lecteur.setVideoOutput(self.ecran)
            self.lecteur.positionChanged.connect(self._position)
        v.addWidget(self.cadre, 1)

        # Barre de lecture et découpe
        barre = QHBoxLayout()
        self.lire = button("▶", None, self.lecture)
        self.lire.setFixedWidth(44)
        barre.addWidget(self.lire)
        self.curseur = QSlider(Qt.Orientation.Horizontal)
        self.curseur.setRange(0, 0)
        self.curseur.sliderMoved.connect(lambda ms: self.lecteur and self.lecteur.setPosition(ms))
        self.curseur.valueChanged.connect(self._sans_lecteur)
        barre.addWidget(self.curseur, 1)
        self.heure = QLabel("0:00.00")
        self.heure.setMinimumWidth(130)
        barre.addWidget(self.heure)
        v.addLayout(barre)

        coupe = QHBoxLayout()
        coupe.addWidget(button("⟦ Début ici", None, self.marquer_debut))
        coupe.addWidget(button("Fin ici ⟧", None, self.marquer_fin))
        self.extrait = QLabel("Toute la vidéo")
        self.extrait.setStyleSheet(f"color: {c['sub']};")
        coupe.addWidget(self.extrait, 1)
        coupe.addWidget(button("Tout garder", None, self.tout))
        v.addLayout(coupe)

        # Réglages d'export
        reg = QHBoxLayout()
        reg.setSpacing(10)
        self.titre = QLineEdit()
        self.titre.setPlaceholderText("Titre affiché au début (facultatif)")
        reg.addWidget(self.titre, 2)
        self.format = QComboBox()
        for k, (lib, _) in S.FORMATS.items():
            self.format.addItem(lib, k)
        reg.addWidget(self.format, 2)
        self.btn_logo = button("Ajouter mon logo…", None, self.choisir_logo)
        reg.addWidget(self.btn_logo)
        self.normaliser = QCheckBox("Son au bon niveau")
        self.normaliser.setToolTip("Règle le volume pour YouTube, TikTok et les réseaux (-14 LUFS).")
        self.normaliser.setChecked(True)
        reg.addWidget(self.normaliser)
        v.addLayout(reg)

        bas = QHBoxLayout()
        self.prog = QProgressBar()
        self.prog.hide()
        bas.addWidget(self.prog, 1)
        self.msg = QLabel("")
        self.msg.setWordWrap(True)
        bas.addWidget(self.msg, 2)
        self.btn_mini = button("Miniature", None, self.faire_miniature)
        bas.addWidget(self.btn_mini)
        self.btn_export = button("Exporter", "primary", self.exporter)
        self.btn_export.setMinimumWidth(120)
        bas.addWidget(self.btn_export)
        v.addLayout(bas)
        self.activer(False)
        if fichier:
            QTimer.singleShot(0, lambda: self.charger(fichier))

    # --- fichiers ---
    def activer(self, oui):
        for w in (self.btn_export, self.btn_mini, self.lire):
            w.setEnabled(oui)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if urls:
            self.charger(urls[0])

    def ouvrir(self):
        dossier = os.path.expanduser("~/Vidéos") if os.path.isdir(os.path.expanduser("~/Vidéos")) else \
            os.path.expanduser("~")
        f, _ = QFileDialog.getOpenFileName(self, "Ouvrir une vidéo", dossier, VIDEOS)
        if f:
            self.charger(f)

    def charger(self, f):
        try:
            self.infos = S.infos(f) if not DEMO else {"duree": 754.2, "largeur": 1920, "hauteur": 1080, "son": True}
        except Exception:
            self.infos = {}
        if not self.infos.get("duree"):
            self.msg.setText("Ce fichier n'est pas une vidéo lisible.")
            return
        self.source = f
        self.debut, self.fin = 0.0, None
        self.curseur.setRange(0, int(self.infos["duree"] * 1000))
        self.msg.setText(f"{os.path.basename(f)} · {self.infos['largeur']}×{self.infos['hauteur']} · "
                         f"{S.temps(self.infos['duree'])}")
        if self.lecteur:
            self.vide.hide()
            self.ecran.show()
            self.lecteur.setSource(QUrl.fromLocalFile(f))
            self.lecteur.pause()
        self.majExtrait()
        self.activer(True)
        self._sans_lecteur(0)

    def choisir_logo(self):
        f, _ = QFileDialog.getOpenFileName(self, "Logo (PNG transparent conseillé)", os.path.expanduser("~/Images"),
                                           "Images (*.png *.jpg *.jpeg *.webp)")
        self.logo = f or None
        self.btn_logo.setText("Logo : " + os.path.basename(f) if f else "Ajouter mon logo…")

    def enregistrer(self):
        if shutil.which("spectacle"):
            p = subprocess.Popen(["spectacle", "--record", "r"], start_new_session=True,
                                 stderr=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
            # Si cette version de Spectacle refuse l'option, on l'ouvre simplement (onglet Enregistrement)
            QTimer.singleShot(1500, lambda: p.poll() not in (None, 0) and
                              subprocess.Popen(["spectacle", "--launchonly"], start_new_session=True))
            self.msg.setText("Choisissez la zone à enregistrer ; la vidéo arrivera dans Vidéos.")
        elif shutil.which("obs"):
            subprocess.Popen(["obs"], start_new_session=True)

    # --- lecture et découpe ---
    def lecture(self):
        if not self.lecteur:
            return
        if self.lecteur.playbackState() == QMediaPlayer.PlaybackState.PlayingState:
            self.lecteur.pause()
            self.lire.setText("▶")
        else:
            self.lecteur.play()
            self.lire.setText("⏸")

    def _position(self, ms):
        if not self.curseur.isSliderDown():
            self.curseur.setValue(ms)
        self.heure.setText(f"{S.temps(ms / 1000)} / {S.temps(self.infos.get('duree', 0))}")
        if self.fin is not None and ms / 1000 >= self.fin and self.lecteur.playbackState() == \
                QMediaPlayer.PlaybackState.PlayingState:
            self.lecteur.pause()
            self.lire.setText("▶")

    def _sans_lecteur(self, ms):
        """Sans module multimédia : on affiche l'image fixe sous le curseur (via ffmpeg)."""
        if self.lecteur or not self.source:
            return
        self.heure.setText(f"{S.temps(ms / 1000)} / {S.temps(self.infos.get('duree', 0))}")
        if not hasattr(self, "_minuteur_image"):
            self._minuteur_image = QTimer(self)
            self._minuteur_image.setSingleShot(True)
            self._minuteur_image.timeout.connect(self._image_fixe)
        self._minuteur_image.start(150)

    def _image_fixe(self):
        from PyQt6.QtGui import QPixmap
        import tempfile
        img = os.path.join(tempfile.gettempdir(), f"studio-apercu-{os.getpid()}.jpg")
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{self.ici():.2f}", "-i", self.source,
                            "-frames:v", "1", "-vf", "scale=960:-2", img], capture_output=True)
        if r.returncode == 0:
            pm = QPixmap(img).scaled(self.cadre.size(), Qt.AspectRatioMode.KeepAspectRatio,
                                     Qt.TransformationMode.SmoothTransformation)
            self.vide.setPixmap(pm)

    def ici(self):
        return self.curseur.value() / 1000

    def marquer_debut(self):
        self.debut = min(self.ici(), self.fin - 0.5 if self.fin else self.ici())
        self.majExtrait()

    def marquer_fin(self):
        self.fin = max(self.ici(), self.debut + 0.5)
        self.majExtrait()

    def tout(self):
        self.debut, self.fin = 0.0, None
        self.majExtrait()

    def majExtrait(self):
        fin = self.fin if self.fin is not None else self.infos.get("duree", 0)
        if self.debut == 0 and self.fin is None:
            self.extrait.setText(f"Toute la vidéo ({S.temps(fin)})")
        else:
            self.extrait.setText(f"Extrait : {S.temps(self.debut)} → {S.temps(fin)}  ·  durée {S.temps(fin - self.debut)}")

    # --- export ---
    def exporter(self):
        fmt = self.format.currentData()
        sortie = S.nom_sortie(self.source, fmt)
        cmd, self.temporaires = S.commande_export(self.source, sortie, fmt, self.debut, self.fin, self.titre.text(),
                                                  self.logo, self.normaliser.isChecked(), self.infos.get("son", True))
        self.sortie = sortie
        self.duree_export = (self.fin if self.fin is not None else self.infos["duree"]) - self.debut
        self.prog.setRange(0, 1000)
        self.prog.setValue(0)
        self.prog.show()
        self.btn_export.setEnabled(False)
        self.msg.setText("Export en cours…")
        if DEMO:
            return
        self.proc = QProcess(self)
        self.proc.readyReadStandardOutput.connect(self._progression)
        self.proc.finished.connect(self._fini)
        self.proc.start(cmd[0], cmd[1:])

    def _progression(self):
        for l in bytes(self.proc.readAllStandardOutput()).decode(errors="replace").splitlines():
            if l.startswith("out_time_us=") and l[12:].strip().isdigit() and self.duree_export > 0:
                self.prog.setValue(min(1000, int(int(l[12:]) / 1e6 / self.duree_export * 1000)))

    def _fini(self, code, _s):
        for t in self.temporaires:
            try:
                os.unlink(t)
            except OSError:
                pass
        self.prog.hide()
        self.btn_export.setEnabled(True)
        if code == 0:
            self.msg.setText(f"Exporté : {os.path.basename(self.sortie)}")
            subprocess.Popen(["dbus-send", "--session", "--dest=org.freedesktop.FileManager1", "--type=method_call",
                              "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1.ShowItems",
                              f"array:string:file://{self.sortie}", "string:"], start_new_session=True)
        else:
            err = bytes(self.proc.readAllStandardError()).decode(errors="replace").strip().splitlines()
            self.msg.setText("L'export a échoué : " + (err[-1] if err else f"code {code}"))

    def faire_miniature(self):
        base = os.path.splitext(S.nom_sortie(self.source, "youtube"))[0].replace(" (montage)", "")
        sortie = base + " - miniature.png"
        if DEMO or S.miniature(self.source, self.ici(), sortie, self.titre.text()):
            self.msg.setText(f"Miniature créée à partir de l'image affichée : {os.path.basename(sortie)}")
        else:
            self.msg.setText("Impossible de créer la miniature.")


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("Studio créateur")
    app.setDesktopFileName("nounoursos-studio")
    app.setStyleSheet(stylesheet())
    if not shutil.which("ffmpeg") and not DEMO:
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.warning(None, "Studio créateur", "ffmpeg est nécessaire (sudo apt install ffmpeg).")
    w = Studio(next((a for a in sys.argv[1:] if not a.startswith("-")), None))
    w.show()
    return app.exec()
