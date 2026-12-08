"""Télécommande : le téléphone pilote l'ordinateur (musique, volume, luminosité, présentation).

On vise le code QR avec l'appareil photo : une page web s'ouvre, sans application à installer.
Réseau local seulement (port 47381), lien impossible à deviner ; tout s'arrête avec la fenêtre.
"""
import json
import os
import re
import secrets
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from .envoi import ip_locale

PORT = 47381


def _run(cmd, timeout=4):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


ACTIONS = {
    "lecture": ["playerctl", "play-pause"], "precedent": ["playerctl", "previous"], "suivant": ["playerctl", "next"],
    "volume-plus": ["wpctl", "set-volume", "-l", "1.0", "@DEFAULT_AUDIO_SINK@", "5%+"],
    "volume-moins": ["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "5%-"],
    "muet": ["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"],
    "lumiere-plus": ["brightnessctl", "set", "+10%"], "lumiere-moins": ["brightnessctl", "set", "10%-"],
    "verrouiller": ["loginctl", "lock-session"],
    "presentation": ["nounoursos-presentation", "basculer"],
}


def etat():
    titre = ""
    r = _run(["playerctl", "metadata", "--format", "{{artist}}|{{title}}|{{status}}"])
    if r and r.returncode == 0 and r.stdout.strip():
        artiste, t, statut = (r.stdout.strip().split("|") + ["", "", ""])[:3]
        titre = " — ".join(x for x in (artiste, t) if x)
        lecture = statut == "Playing"
    else:
        lecture = False
    volume, muet = None, False
    r = _run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
    if r and r.returncode == 0:
        m = re.search(r"([\d.]+)", r.stdout)
        volume = round(float(m.group(1)) * 100) if m else None
        muet = "MUTED" in r.stdout
    try:
        from .presentation import actif
        presentation = bool(actif())
    except Exception:
        presentation = False
    return {"titre": titre, "lecture": lecture, "volume": volume, "muet": muet, "presentation": presentation}


PAGE = """<!doctype html><html lang="fr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,user-scalable=no">
<meta name="apple-mobile-web-app-capable" content="yes"><title>Télécommande NounoursOS</title>
<style>
:root{--fond:#1B1329;--carte:#2A2040;--texte:#EDE6DC;--doux:#A89FB2;--miel:#D98A3F}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
body{margin:0;padding:22px 18px 28px;background:var(--fond);color:var(--texte);
font-family:-apple-system,system-ui,sans-serif}
h1{font-size:19px;font-weight:600;margin:0 0 2px}.doux{color:var(--doux);font-size:14px;margin:0 0 18px}
.titre{background:var(--carte);border-radius:16px;padding:14px 16px;margin-bottom:14px;min-height:52px}
.titre b{display:block;font-size:15px;font-weight:600}.titre span{color:var(--doux);font-size:13px}
.rang{display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;margin-bottom:10px}
.rang.deux{grid-template-columns:1fr 1fr}
button{font-family:inherit;border:0;border-radius:16px;background:var(--carte);color:var(--texte);font-size:16px;
padding:20px 6px;font-weight:600}
button:active{transform:scale(.97);background:#382c55}
.principal{background:var(--miel);color:#1B1329}
.actif{outline:2px solid var(--miel)}
h2{font-size:13px;color:var(--doux);font-weight:600;margin:18px 2px 8px}
svg{width:26px;height:26px;fill:none;stroke:currentColor;stroke-width:2;stroke-linecap:round;stroke-linejoin:round}
</style></head><body>
<h1>Télécommande</h1><p class="doux">NounoursOS · reste ouverte tant que la fenêtre l'est</p>
<div class="titre"><b id="titre">Aucune musique</b><span id="info"></span></div>
<div class="rang">
<button onclick="a('precedent')" aria-label="Précédent"><svg viewBox="0 0 24 24"><path d="M18 6l-8 6 8 6zM6 6v12"/></svg></button>
<button class="principal" id="lecture" onclick="a('lecture')" aria-label="Lecture"><svg viewBox="0 0 24 24"><path d="M8 5l11 7-11 7z"/></svg></button>
<button onclick="a('suivant')" aria-label="Suivant"><svg viewBox="0 0 24 24"><path d="M6 6l8 6-8 6zM18 6v12"/></svg></button>
</div>
<h2>Volume</h2>
<div class="rang">
<button onclick="a('volume-moins')">−</button><button id="muet" onclick="a('muet')">Muet</button><button onclick="a('volume-plus')">+</button>
</div>
<h2>Écran</h2>
<div class="rang deux"><button onclick="a('lumiere-moins')">Moins lumineux</button><button onclick="a('lumiere-plus')">Plus lumineux</button></div>
<div class="rang deux"><button id="presentation" onclick="a('presentation')">Mode présentation</button><button onclick="a('verrouiller')">Verrouiller</button></div>
<script>
const J=location.pathname.replace(/\\/$/,"");
function a(n){fetch(J+"/action/"+n,{method:"POST"}).then(()=>setTimeout(maj,250))}
function maj(){fetch(J+"/etat").then(r=>r.json()).then(e=>{
 document.getElementById("titre").textContent=e.titre||"Aucune musique";
 document.getElementById("info").textContent=e.volume==null?"":("Volume "+e.volume+" %"+(e.muet?" · muet":""));
 document.getElementById("lecture").innerHTML=e.lecture?'<svg viewBox="0 0 24 24"><path d="M8 5v14M16 5v14"/></svg>':'<svg viewBox="0 0 24 24"><path d="M8 5l11 7-11 7z"/></svg>';
 document.getElementById("muet").classList.toggle("actif",e.muet);
 document.getElementById("presentation").classList.toggle("actif",e.presentation);
}).catch(()=>{document.getElementById("titre").textContent="Ordinateur injoignable"})}
maj();setInterval(maj,2500);
</script></body></html>"""


class Telecommande:
    def __init__(self, port=PORT):
        self.jeton = secrets.token_urlsafe(9)
        self.actions = 0
        tc = self

        class Gestion(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def _repondre(self, code, corps, type_="text/html; charset=utf-8"):
                b = corps.encode() if isinstance(corps, str) else corps
                self.send_response(code)
                self.send_header("Content-Type", type_)
                self.send_header("Content-Length", str(len(b)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(b)

            def _morceaux(self):
                m = self.path.split("?")[0].strip("/").split("/")
                return m if m and m[0] == tc.jeton else None

            def do_GET(self):
                m = self._morceaux()
                if m is None:
                    return self._repondre(404, "Introuvable")
                if len(m) == 1:
                    return self._repondre(200, PAGE)
                if m[1:] == ["etat"]:
                    return self._repondre(200, json.dumps(etat()), "application/json")
                return self._repondre(404, "Introuvable")

            def do_POST(self):
                m = self._morceaux()
                if m is None or len(m) != 3 or m[1] != "action" or m[2] not in ACTIONS:
                    return self._repondre(404, "Introuvable")
                cmd = ACTIONS[m[2]]
                if not shutil.which(cmd[0]):
                    return self._repondre(503, json.dumps({"erreur": f"{cmd[0]} absent"}), "application/json")
                r = _run(cmd)
                tc.actions += 1
                return self._repondre(200 if r and r.returncode == 0 else 500, "{}", "application/json")

        try:
            self.serveur = ThreadingHTTPServer(("0.0.0.0", port), Gestion)
        except OSError:
            self.serveur = ThreadingHTTPServer(("0.0.0.0", 0), Gestion)
        self.port = self.serveur.server_address[1]
        threading.Thread(target=self.serveur.serve_forever, daemon=True).start()

    def adresse(self):
        return f"http://{ip_locale()}:{self.port}/{self.jeton}"

    def arreter(self):
        self.serveur.shutdown()
        self.serveur.server_close()


def main():
    import io
    from PyQt6.QtCore import Qt, QTimer
    from PyQt6.QtGui import QIcon, QPixmap, QImage
    from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout, QLabel, QHBoxLayout
    from . import stylesheet, label, button

    app = QApplication(sys.argv)
    app.setApplicationName("nounoursos-telecommande")
    app.setApplicationDisplayName("Télécommande")
    app.setDesktopFileName("nounoursos-telecommande")
    app.setStyleSheet(stylesheet(scoped=True))
    tc = Telecommande()
    url = tc.adresse()
    w = QWidget()
    w.setWindowTitle("Télécommande")
    w.setWindowIcon(QIcon.fromTheme("nounoursos-app-telecommande"))
    lay = QVBoxLayout(w)
    lay.setContentsMargins(28, 24, 28, 22)
    lay.setSpacing(10)
    t = label("Télécommande")
    t.setStyleSheet("font-size: 15pt; font-weight: 600;")
    lay.addWidget(t, 0, Qt.AlignmentFlag.AlignHCenter)
    lay.addWidget(label("Visez ce code avec l'appareil photo du téléphone : musique, volume, luminosité et "
                        "mode présentation se pilotent depuis la page qui s'ouvre.", "sub", wrap=True))
    qr = QLabel()
    try:
        import qrcode
        b = io.BytesIO()
        qrcode.make(url, border=2, box_size=8).save(b, format="PNG")
        qr.setPixmap(QPixmap.fromImage(QImage.fromData(b.getvalue())).scaled(
            230, 230, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation))
    except Exception:
        qr.setText(url)
    lay.addWidget(qr, 0, Qt.AlignmentFlag.AlignHCenter)
    lien = label(url, "sub")
    lien.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    lay.addWidget(lien, 0, Qt.AlignmentFlag.AlignHCenter)
    etat_l = label("Le téléphone doit être sur le même Wi-Fi.", "sub", wrap=True)
    lay.addWidget(etat_l, 0, Qt.AlignmentFlag.AlignHCenter)
    bas = QHBoxLayout()
    bas.addWidget(button("Le téléphone n'y arrive pas", slot=lambda: (
        subprocess.Popen(["pkexec", "/usr/libexec/nounoursos/nounoursos-root-helper", "parefeu", "service",
                          "telecommande", "on"]),
        etat_l.setText("Le pare-feu laisse maintenant passer la télécommande sur le réseau local."))))
    bas.addStretch()
    bas.addWidget(button("Arrêter", "primary", w.close))
    lay.addLayout(bas)
    minuterie = QTimer(w)
    minuterie.timeout.connect(lambda: etat_l.setText(
        f"Connectée : {tc.actions} commande{'s' if tc.actions > 1 else ''} reçue{'s' if tc.actions > 1 else ''}."
        if tc.actions else "Le téléphone doit être sur le même Wi-Fi."))
    minuterie.start(1500)
    w.resize(420, 540)
    w.show()
    code = app.exec()
    tc.arreter()
    return code
