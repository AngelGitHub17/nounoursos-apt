"""Envoyer vers un téléphone : un code QR, et le téléphone télécharge (iPhone, Android, autre PC).

Aucune application à installer sur le téléphone : son appareil photo lit le code, le navigateur
télécharge. Un petit serveur tourne le temps de l'envoi, sur le réseau local seulement
(port 47380, ouvert au réseau local par le pare-feu), avec un lien impossible à deviner.
Il s'arrête quand la fenêtre se ferme ou au bout de 15 minutes.
"""
import html
import io
import os
import secrets
import socket
import sys
import threading
import time
import urllib.parse
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 47380
DUREE = 15 * 60


def ip_locale():
    """Adresse de l'ordinateur sur le réseau local (celle qui sert à sortir)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.0.2.1", 9))          # adresse de documentation : rien n'est envoyé
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def _taille(n):
    for u in ("octets", "Ko", "Mo", "Go"):
        if n < 1024 or u == "Go":
            return (f"{n:.0f} {u}" if u == "octets" else f"{n:.1f} {u}").replace(".", ",")
        n /= 1024


class Envoi:
    """Sert une liste de fichiers sous /<jeton>/…"""

    def __init__(self, fichiers, port=PORT):
        self.fichiers = [os.path.abspath(f) for f in fichiers if os.path.isfile(f)]
        self.jeton = secrets.token_urlsafe(9)
        self.telechargements = 0
        self.fin = time.time() + DUREE
        envoi = self

        class Gestion(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _envoyer_fichier(self, chemin):
                taille = os.path.getsize(chemin)
                nom = os.path.basename(chemin)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(taille))
                self.send_header("Content-Disposition",
                                 "attachment; filename*=UTF-8''" + urllib.parse.quote(nom))
                self.end_headers()
                with open(chemin, "rb") as f:
                    while True:
                        bloc = f.read(1 << 16)
                        if not bloc:
                            break
                        self.wfile.write(bloc)
                envoi.telechargements += 1

            def do_GET(self):
                morceaux = urllib.parse.unquote(self.path).strip("/").split("/")
                if not morceaux or morceaux[0] != envoi.jeton or time.time() > envoi.fin:
                    self.send_error(404)
                    return
                try:
                    if len(morceaux) == 1:                       # page : la liste des fichiers
                        return self._page()
                    if morceaux[1] == "tout.zip":
                        return self._zip()
                    i = int(morceaux[1])
                    return self._envoyer_fichier(envoi.fichiers[i])
                except (ValueError, IndexError, OSError):
                    self.send_error(404)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def _page(self):
                lignes = "".join(
                    f'<a class="f" href="/{envoi.jeton}/{i}"><b>{html.escape(os.path.basename(f))}</b>'
                    f'<span>{_taille(os.path.getsize(f))}</span></a>' for i, f in enumerate(envoi.fichiers))
                tout = (f'<a class="t" href="/{envoi.jeton}/tout.zip">Tout télécharger (zip)</a>'
                        if len(envoi.fichiers) > 1 else "")
                page = f"""<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Depuis NounoursOS</title>
<style>body{{font-family:-apple-system,system-ui,sans-serif;margin:0;padding:24px;background:#F7F3EE;color:#1B1329}}
h1{{font-size:20px;margin:0 0 4px}}p{{color:#6b6478;margin:0 0 18px}}
.f{{display:flex;justify-content:space-between;gap:12px;padding:16px;margin:0 0 10px;background:#fff;
border-radius:14px;text-decoration:none;color:inherit;box-shadow:0 1px 3px rgba(0,0,0,.08)}}
.f b{{font-weight:600;word-break:break-all}}.f span{{color:#6b6478;white-space:nowrap}}
.t{{display:block;text-align:center;padding:14px;border-radius:14px;background:#D98A3F;color:#fff;
text-decoration:none;font-weight:600}}</style></head><body>
<h1>Fichiers envoyés depuis NounoursOS</h1><p>Touchez un fichier pour le télécharger.</p>{lignes}{tout}</body></html>"""
                corps = page.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(corps)))
                self.end_headers()
                self.wfile.write(corps)

            def _zip(self):
                tampon = io.BytesIO()
                with zipfile.ZipFile(tampon, "w", zipfile.ZIP_STORED) as z:
                    for f in envoi.fichiers:
                        z.write(f, os.path.basename(f))
                corps = tampon.getvalue()
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Length", str(len(corps)))
                self.send_header("Content-Disposition", 'attachment; filename="NounoursOS.zip"')
                self.end_headers()
                self.wfile.write(corps)
                envoi.telechargements += 1

        try:
            self.serveur = ThreadingHTTPServer(("0.0.0.0", port), Gestion)
        except OSError:                                    # port pris (un autre envoi) : un port libre
            self.serveur = ThreadingHTTPServer(("0.0.0.0", 0), Gestion)
        self.port = self.serveur.server_address[1]
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()

    def adresse(self):
        cible = f"{self.jeton}/0" if len(self.fichiers) == 1 else self.jeton
        return f"http://{ip_locale()}:{self.port}/{cible}"

    def arreter(self):
        self.serveur.shutdown()
        self.serveur.server_close()


def main(argv=None):
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtGui import QIcon, QPixmap, QImage
    from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QHBoxLayout
    from . import stylesheet, label, button

    argv = argv if argv is not None else sys.argv[1:]
    fichiers = [f for f in argv if os.path.isfile(f)]
    app = QApplication(sys.argv)
    app.setApplicationName("nounoursos-envoyer")
    app.setApplicationDisplayName("Envoyer vers un téléphone")
    app.setDesktopFileName("nounoursos-envoyer-telephone")
    app.setStyleSheet(stylesheet(scoped=True))
    if not fichiers:
        print("Aucun fichier à envoyer.", file=sys.stderr)
        return 1
    envoi = Envoi(fichiers)
    url = envoi.adresse()

    w = QWidget()
    w.setWindowTitle("Envoyer vers un téléphone")
    w.setWindowIcon(QIcon.fromTheme("smartphone"))
    lay = QVBoxLayout(w)
    lay.setContentsMargins(28, 24, 28, 22)
    lay.setSpacing(10)
    titre = (os.path.basename(fichiers[0]) if len(fichiers) == 1 else f"{len(fichiers)} fichiers")
    t = label(titre)
    t.setStyleSheet("font-size: 15pt; font-weight: 600;")
    lay.addWidget(t, 0, Qt.AlignmentFlag.AlignHCenter)
    lay.addWidget(label("Visez ce code avec l'appareil photo du téléphone, puis touchez le lien.", "sub",
                        wrap=True), 0, Qt.AlignmentFlag.AlignHCenter)
    qr = QLabel()
    try:
        import qrcode
        img = qrcode.make(url, border=2, box_size=8)
        b = io.BytesIO()
        img.save(b, format="PNG")
        pm = QPixmap.fromImage(QImage.fromData(b.getvalue())).scaled(
            240, 240, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation)
        qr.setPixmap(pm)
    except Exception:
        qr.setText(url)
    lay.addWidget(qr, 0, Qt.AlignmentFlag.AlignHCenter)
    lien = label(url, "sub")
    lien.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    lay.addWidget(lien, 0, Qt.AlignmentFlag.AlignHCenter)
    etat = label("Le téléphone doit être sur le même Wi-Fi.", "sub", wrap=True)
    lay.addWidget(etat, 0, Qt.AlignmentFlag.AlignHCenter)
    bas = QHBoxLayout()
    bas.addWidget(button("Le téléphone n'y arrive pas", slot=lambda: (
        __import__("subprocess").Popen(["pkexec", "/usr/libexec/nounoursos/nounoursos-root-helper", "parefeu",
                                        "service", "envoi", "on"]),
        etat.setText("Le pare-feu laisse maintenant passer l'envoi sur le réseau local. Réessayez."))))
    bas.addStretch()
    bas.addWidget(button("Terminer", "primary", w.close))
    lay.addLayout(bas)

    def tic():
        reste = int(envoi.fin - time.time())
        if reste <= 0:
            w.close()
            return
        n = envoi.telechargements
        etat.setText((f"Téléchargé {n} fois. " if n else "Le téléphone doit être sur le même Wi-Fi. ")
                     + f"Le lien s'arrête dans {reste // 60 + 1} min.")
    minuterie = QTimer(w)
    minuterie.timeout.connect(tic)
    minuterie.start(1000)
    w.resize(420, 520)
    w.show()
    code = app.exec()
    envoi.arreter()
    return code
