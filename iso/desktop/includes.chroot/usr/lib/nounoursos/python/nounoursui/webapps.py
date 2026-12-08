"""Sites en applications : YouTube, Deezer, ChatGPT… dans leur propre fenêtre, avec une icône dans le menu.

Sans Qt. Un fichier .desktop par site (~/.local/share/applications/nounoursos-web-<nom>.desktop),
ouvert par un navigateur à base de Chromium en mode « application » (sans barre d'adresse) ;
Firefox, qui n'a pas ce mode, ouvre une fenêtre à part. L'icône est celle du site (apple-touch-icon,
sinon l'icône déclarée, sinon /favicon.ico).
"""
import html.parser
import io
import os
import re
import shutil
import unicodedata
import urllib.parse
import urllib.request

DONNEES = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
APPS = os.path.join(DONNEES, "applications")
ICONES = os.path.join(DONNEES, "icons", "nounoursos-web")
PREFIXE = "nounoursos-web-"
MARQUE = "X-NounoursOS-Web"
NAVIGATEURS = ["chromium", "google-chrome", "google-chrome-stable", "brave-browser", "microsoft-edge",
               "vivaldi", "firefox-esr", "firefox"]
AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131 Safari/537.36"
# Suggestions affichées dans Paramètres
SUGGESTIONS = [("YouTube", "https://www.youtube.com/"), ("Deezer", "https://www.deezer.com/"),
               ("Spotify", "https://open.spotify.com/"), ("Netflix", "https://www.netflix.com/"),
               ("ChatGPT", "https://chatgpt.com/"), ("WhatsApp", "https://web.whatsapp.com/"),
               ("Gmail", "https://mail.google.com/"), ("Outlook", "https://outlook.live.com/"),
               ("Twitch", "https://www.twitch.tv/"), ("Canva", "https://www.canva.com/")]


def normaliser_url(u):
    u = u.strip()
    if not u:
        raise ValueError("Adresse vide.")
    if not re.match(r"^https?://", u, re.I):
        u = "https://" + u
    p = urllib.parse.urlsplit(u)
    if not p.hostname or "." not in p.hostname or " " in u:
        raise ValueError("Cette adresse ne ressemble pas à un site web.")
    return urllib.parse.urlunsplit((p.scheme.lower(), p.netloc.lower(), p.path or "/", p.query, ""))


def slug(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:40] or "site"


def nom_par_defaut(url):
    h = urllib.parse.urlsplit(url).hostname or "site"
    h = re.sub(r"^(www|web|app|open|m)\.", "", h)
    return h.split(".")[0].capitalize()


def navigateur():
    for n in NAVIGATEURS:
        if shutil.which(n):
            return n
    return None


def _wm_class(url):
    """Classe de fenêtre que Chromium donne à une appli (--app) : regroupe la fenêtre sous son icône."""
    p = urllib.parse.urlsplit(url)
    chemin = (p.path or "/").replace("/", "_")
    return f"chrome-{p.netloc}_{chemin}-Default"


def commande(nav, url):
    if "firefox" in nav:
        return [nav, "--new-window", url]
    return [nav, f"--app={url}"]


class _Liens(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.icones, self.titre, self._dans_titre = [], "", False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "link" and a.get("href"):
            rel = (a.get("rel") or "").lower()
            taille = 0
            m = re.search(r"(\d+)x\d+", a.get("sizes") or "")
            if m:
                taille = int(m.group(1))
            if "apple-touch-icon" in rel:
                self.icones.append((2, taille or 180, a["href"]))
            elif "icon" in rel.split():
                self.icones.append((1, taille, a["href"]))
        elif tag == "meta" and (a.get("property") == "og:site_name") and a.get("content"):
            self.titre = self.titre or a["content"]
        elif tag == "title":
            self._dans_titre = True

    def handle_endtag(self, tag):
        if tag == "title":
            self._dans_titre = False

    def handle_data(self, data):
        if self._dans_titre and not self.titre:
            self.titre = data.strip()


def _telecharger(url, limite=2 * 1024 ** 2, delai=8):
    req = urllib.request.Request(url, headers={"User-Agent": AGENT, "Accept-Language": "fr-FR,fr;q=0.9"})
    with urllib.request.urlopen(req, timeout=delai) as r:
        return r.read(limite), r.geturl(), r.headers.get_content_type()


def infos(url):
    """(titre, [adresses d'icônes, la meilleure d'abord]) ; vide si le site ne répond pas."""
    try:
        corps, finale, _t = _telecharger(url)
    except Exception:
        return "", [urllib.parse.urljoin(url, "/favicon.ico")]
    p = _Liens()
    try:
        p.feed(corps.decode("utf-8", "replace"))
    except Exception:
        pass
    icones = [urllib.parse.urljoin(finale, h) for _r, _t, h in sorted(p.icones, key=lambda x: (-x[0], -x[1]))
              if not h.startswith("data:")]
    icones.append(urllib.parse.urljoin(finale, "/favicon.ico"))
    titre = re.split(r"\s+[-|–—·]\s+", p.titre)[0].strip()[:40] if p.titre else ""
    return titre, icones


def enregistrer_icone(adresses, cible):
    """Télécharge la première icône lisible et l'écrit en PNG 256 px (Qt si présent, sinon PIL)."""
    for a in adresses:
        try:
            data, _f, _t = _telecharger(a)
        except Exception:
            continue
        if len(data) < 64:
            continue
        try:
            from PIL import Image
            img = Image.open(io.BytesIO(data))
            if getattr(img, "n_frames", 1) > 1 and a.endswith(".ico"):
                img = max((img.ico.getimage(s) for s in img.ico.sizes()), key=lambda i: i.size[0])
            img = img.convert("RGBA")
            if img.size[0] < 16:
                continue
            img.thumbnail((256, 256))
            os.makedirs(os.path.dirname(cible), exist_ok=True)
            img.save(cible, "PNG")
            return True
        except Exception:
            try:
                from PyQt6.QtCore import Qt
                from PyQt6.QtGui import QImage
                q = QImage.fromData(data)
                if not q.isNull() and q.width() >= 16:
                    os.makedirs(os.path.dirname(cible), exist_ok=True)
                    return q.scaled(256, 256, Qt.AspectRatioMode.KeepAspectRatio,
                                    Qt.TransformationMode.SmoothTransformation).save(cible, "PNG")
            except Exception:
                pass
    return False


def creer(url, nom=None, nav=None):
    """Crée l'application ; renvoie {nom, url, fichier, icone}."""
    url = normaliser_url(url)
    nav = nav or navigateur()
    if not nav:
        raise RuntimeError("Aucun navigateur installé : installez Chromium depuis le Magasin.")
    titre, icones = infos(url)
    nom = (nom or "").strip() or titre or nom_par_defaut(url)
    ident = slug(nom)
    fichier = os.path.join(APPS, f"{PREFIXE}{ident}.desktop")
    icone = os.path.join(ICONES, ident + ".png")
    if not enregistrer_icone(icones, icone):
        icone = "applications-internet"
    exe = " ".join(_echapper(a) for a in commande(nav, url))
    os.makedirs(APPS, exist_ok=True)
    contenu = ["[Desktop Entry]", "Type=Application", f"Name={_ligne(nom)}",
               f"Comment=Site {urllib.parse.urlsplit(url).hostname} dans sa propre fenêtre", f"Exec={exe}",
               f"Icon={icone}", "Categories=Network;", f"Keywords={_ligne(ident)};site;web;",
               "StartupNotify=true", f"{MARQUE}={url}"]
    if "firefox" not in nav:
        contenu.append(f"StartupWMClass={_wm_class(url)}")
    tmp = fichier + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(contenu) + "\n")
    os.chmod(tmp, 0o755)
    os.replace(tmp, fichier)
    _rafraichir()
    return {"nom": nom, "url": url, "fichier": fichier, "icone": icone}


def _ligne(t):
    return re.sub(r"[\r\n;]", " ", t).strip()


def _echapper(a):
    """Argument pour la ligne Exec (spécification Desktop Entry : guillemets, % doublés)."""
    a = a.replace("%", "%%")
    if re.search(r'[\s"\'\\$`]', a):
        a = '"' + a.replace("\\", "\\\\").replace('"', '\\"').replace("`", "\\`").replace("$", "\\$") + '"'
    return a


def liste():
    res = []
    try:
        noms = sorted(os.listdir(APPS))
    except OSError:
        return res
    for n in noms:
        if not (n.startswith(PREFIXE) and n.endswith(".desktop")):
            continue
        champs = {}
        try:
            with open(os.path.join(APPS, n), encoding="utf-8") as f:
                for l in f:
                    k, _, v = l.rstrip("\n").partition("=")
                    champs.setdefault(k, v)
        except OSError:
            continue
        if MARQUE in champs:
            res.append({"nom": champs.get("Name", n), "url": champs[MARQUE], "fichier": os.path.join(APPS, n),
                        "icone": champs.get("Icon", "")})
    return res


def supprimer(fichier):
    fichier = os.path.realpath(fichier)
    if os.path.dirname(fichier) != os.path.realpath(APPS) or not os.path.basename(fichier).startswith(PREFIXE):
        raise ValueError("Ce n'est pas un site en application.")
    for a in liste():
        if os.path.realpath(a["fichier"]) == fichier and a["icone"].startswith(ICONES):
            try:
                os.remove(a["icone"])
            except OSError:
                pass
    os.remove(fichier)
    _rafraichir()


def _rafraichir():
    import subprocess
    for cmd in (["update-desktop-database", "-q", APPS], ["kbuildsycoca6"]):
        if shutil.which(cmd[0]):
            try:
                subprocess.run(cmd, capture_output=True, timeout=30)
            except (OSError, subprocess.TimeoutExpired):
                pass
