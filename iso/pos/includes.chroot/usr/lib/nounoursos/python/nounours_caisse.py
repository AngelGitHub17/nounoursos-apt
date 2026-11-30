"""NounoursOS for POS — réglages de la caisse et pont d'impression ESC/POS (sans Qt).

Le pont écoute sur 127.0.0.1:8765 uniquement. La caisse (application NounoursPOS ou site web
ouvert en mode kiosque) lui envoie :
  POST /ticket   {"lignes": [{"texte": "...", "gras": bool, "centre": bool, "grand": bool,
                   "droite": "12,50 €"}], "coupe": true, "tiroir": false}
  POST /tiroir   ouvre le tiroir-caisse (branché sur l'imprimante)
  GET  /etat     {"imprimante": "...", "pret": bool, "magasin": "..."}
Seule l'origine du site de caisse configuré est acceptée (CORS), comme ça une page quelconque
ne peut pas imprimer ni ouvrir le tiroir.
"""
import hashlib
import hmac
import json
import os
import re
import socket
import unicodedata
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

CONF = os.environ.get("NOUNOURSOS_CAISSE_CONF", "/var/lib/nounoursos-caisse/caisse.json")
PORT = 8765
DEFAUT = {"magasin": "", "mode": "web", "url": "", "imprimante": "auto", "largeur": 48, "tiroir": True,
          "rotation": "normal", "pin": "", "pied": "Merci de votre visite !"}

ESC, GS = b"\x1b", b"\x1d"
INIT = ESC + b"@" + ESC + b"t\x13"                 # réinitialiser + page de code 858 (accents, €)
COUPE = GS + b"V\x42\x03"                          # avance de 3 lignes puis coupe partielle
TIROIR = ESC + b"p\x00\x19\xfa"                    # impulsion sur la broche 2 du tiroir


def lire():
    c = dict(DEFAUT)
    try:
        with open(CONF, encoding="utf-8") as f:
            c.update(json.load(f))
    except (OSError, ValueError):
        pass
    return c


def ecrire(c):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    tmp = CONF + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
    os.chmod(tmp, 0o644)
    os.replace(tmp, CONF)


def hacher(pin):
    sel = os.urandom(12).hex()
    return "pbkdf2$" + sel + "$" + hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(sel), 200_000).hex()


def verifier(pin, stocke):
    try:
        _, sel, h = stocke.split("$")
    except ValueError:
        return False
    calc = hashlib.pbkdf2_hmac("sha256", pin.encode(), bytes.fromhex(sel), 200_000).hex()
    return hmac.compare_digest(calc, h)


def configuree(c=None):
    c = c or lire()
    return (c["mode"] == "app" and os.path.exists("/usr/bin/nounourspos")) or bool(c.get("url"))


def origine(url):
    p = urlsplit(url or "")
    return f"{p.scheme}://{p.netloc}" if p.scheme in ("http", "https") and p.netloc else None


def texte(t):
    """Texte → octets CP858 (ce qui n'existe pas devient sa lettre sans accent, ou ?)."""
    t = str(t).replace("’", "'").replace(" ", " ").replace(" ", " ")
    res = bytearray()
    for ch in t:
        try:
            res += ch.encode("cp858")
        except UnicodeEncodeError:
            base = unicodedata.normalize("NFD", ch).encode("ascii", "ignore")
            res += base or b"?"
    return bytes(res)


def ticket(lignes, largeur=48, coupe=True, tiroir=False):
    """Construit les octets ESC/POS d'un ticket."""
    largeur = 32 if int(largeur) <= 32 else 48
    out = bytearray(INIT)
    if tiroir:
        out += TIROIR
    for l in lignes:
        if isinstance(l, str):
            l = {"texte": l}
        t = str(l.get("texte", ""))
        droite = str(l.get("droite", ""))
        grand = bool(l.get("grand"))
        out += ESC + b"a" + (b"\x01" if l.get("centre") else b"\x00")
        out += ESC + b"E" + (b"\x01" if l.get("gras") else b"\x00")
        out += GS + b"!" + (b"\x11" if grand else b"\x00")
        if l.get("separateur"):
            out += texte("-" * largeur) + b"\n"
            continue
        if droite:
            place = (largeur // 2 if grand else largeur) - len(droite) - 1
            t = (t[:place] if len(t) > place else t).ljust(place) + " " + droite
        out += texte(t) + b"\n"
    out += ESC + b"a\x00" + ESC + b"E\x00" + GS + b"!\x00"
    if coupe:
        out += COUPE
    return bytes(out)


def imprimantes():
    """Imprimantes USB vues par le noyau (pilote usblp)."""
    return sorted(f"/dev/usb/{d}" for d in os.listdir("/dev/usb") if d.startswith("lp")) \
        if os.path.isdir("/dev/usb") else []


def envoyer(donnees, c=None):
    c = c or lire()
    cible = c.get("imprimante") or "auto"
    if cible == "aucune":
        raise OSError("Aucune imprimante configurée")
    if cible == "auto":
        usb = imprimantes()
        if not usb:
            raise OSError("Aucune imprimante USB détectée")
        cible = usb[0]
    m = re.fullmatch(r"(?:tcp://)?([\w.-]+):(\d{2,5})", cible)
    if m and not cible.startswith("/"):
        try:
            with socket.create_connection((m.group(1), int(m.group(2))), timeout=5) as s:
                s.sendall(donnees)
        except OSError:
            raise OSError(f"L'imprimante réseau {cible} ne répond pas (allumée ? même réseau ?)") from None
        return cible
    if not cible.startswith("/dev/"):
        raise OSError(f"Imprimante invalide : {cible}")
    try:
        with open(cible, "wb", buffering=0) as f:
            f.write(donnees)
    except FileNotFoundError:
        raise OSError("L'imprimante USB est débranchée ou éteinte") from None
    except PermissionError:
        raise OSError(f"Accès refusé à {cible} (groupe lp)") from None
    return cible


def ticket_essai(c=None):
    c = c or lire()
    lignes = [{"texte": c.get("magasin") or "NounoursOS for POS", "centre": True, "gras": True, "grand": True},
              {"texte": "Ticket d'essai", "centre": True}, {"separateur": True},
              {"texte": "Café crème", "droite": "2,20 €"}, {"texte": "Croissant", "droite": "1,30 €"},
              {"separateur": True}, {"texte": "TOTAL", "droite": "3,50 €", "gras": True},
              {"texte": ""}, {"texte": c.get("pied") or "", "centre": True}]
    return ticket(lignes, c.get("largeur", 48), coupe=True, tiroir=False)


class Pont(BaseHTTPRequestHandler):
    server_version = "NounoursCaisse/1"

    def log_message(self, fmt, *args):
        pass

    def _entetes_cors(self):
        c = lire()
        o = self.headers.get("Origin")
        permise = origine(c.get("url"))
        if o and o == permise:
            self.send_header("Access-Control-Allow-Origin", o)
            self.send_header("Vary", "Origin")
            self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Allow-Private-Network", "true")
        return o is None or o == permise

    def _repondre(self, code, obj):
        corps = json.dumps(obj, ensure_ascii=False).encode()
        self.send_response(code)
        ok = self._entetes_cors()
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.end_headers()
        self.wfile.write(corps)
        return ok

    def do_OPTIONS(self):
        self.send_response(204)
        self._entetes_cors()
        self.send_header("Content-Length", "0")
        self.end_headers()

    def _autorise(self):
        o = self.headers.get("Origin")
        return o is None or o == origine(lire().get("url"))

    def do_GET(self):
        if self.path.split("?")[0] != "/etat":
            return self._repondre(404, {"erreur": "inconnu"})
        c = lire()
        usb = imprimantes()
        cible = c.get("imprimante")
        pret = bool(usb) if cible == "auto" else cible not in ("", "aucune")
        self._repondre(200, {"magasin": c.get("magasin"), "imprimante": cible, "usb": usb, "pret": pret,
                             "largeur": c.get("largeur")})

    def do_POST(self):
        if not self._autorise():
            return self._repondre(403, {"erreur": "Origine non autorisée"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 256 * 1024:
                return self._repondre(413, {"erreur": "Ticket trop long"})
            corps = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError, OSError):
            return self._repondre(400, {"erreur": "JSON invalide"})
        c = lire()
        chemin = self.path.split("?")[0]
        try:
            if chemin == "/ticket":
                lignes = corps.get("lignes")
                if not isinstance(lignes, list) or len(lignes) > 500:
                    return self._repondre(400, {"erreur": "lignes manquantes"})
                d = ticket(lignes, c.get("largeur", 48), bool(corps.get("coupe", True)),
                           bool(corps.get("tiroir")) and c.get("tiroir", True))
            elif chemin == "/tiroir":
                if not c.get("tiroir", True):
                    return self._repondre(409, {"erreur": "Pas de tiroir-caisse configuré"})
                d = INIT + TIROIR
            elif chemin == "/essai":
                d = ticket_essai(c)
            else:
                return self._repondre(404, {"erreur": "inconnu"})
            return self._repondre(200, {"ok": True, "imprimante": envoyer(d, c)})
        except OSError as e:
            return self._repondre(503, {"erreur": str(e)})


def servir(port=PORT):
    ThreadingHTTPServer.allow_reuse_address = True
    ThreadingHTTPServer(("127.0.0.1", port), Pont).serve_forever()
