"""Clé d'installation : télécharger l'ISO officielle de NounoursOS et l'écrire sur une clé USB.

Sans Qt. L'ISO vient des Releases GitHub de NounoursOS (en deux morceaux quand elle dépasse 2 Gio :
ils sont recollés pendant le téléchargement) et son SHA-256 est vérifié avant l'écriture.
L'écriture passe par le helper root (`cle-usb ecrire <disque> <iso>`), qui n'accepte qu'un disque USB
entier, jamais celui du système.
"""
import hashlib
import json
import os
import re
import subprocess
import urllib.request

DEPOT = os.environ.get("NOUNOURSOS_DEPOT_ISO", "AngelGitHub17/nounoursos-apt")
API = os.environ.get("NOUNOURSOS_API_GITHUB", "https://api.github.com")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "nounoursos", "iso")
EDITIONS = [("desktop", "NounoursOS"), ("nt", "NounoursOS NT"), ("server", "NounoursOS Server"),
            ("pos", "NounoursOS for POS"), ("pos-server", "NounoursOS for POS Server")]
TAILLE_MIN = 4 * 10 ** 9          # une clé de 4 Go au moins
TAILLE_MAX = 256 * 1024 ** 3      # au-delà, c'est sans doute un disque externe à ne pas effacer


class ErreurCle(Exception):
    pass


def _json(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json",
                                               "User-Agent": "NounoursOS-cle-usb"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def editions():
    """{édition: {version, nom, morceaux: [(url, taille)], sha256_url, taille}} de la dernière version publiée."""
    try:
        rel = _json(f"{API}/repos/{DEPOT}/releases?per_page=20")
    except Exception as e:
        raise ErreurCle("Impossible de joindre GitHub : vérifiez la connexion à Internet.") from e
    for r in rel:
        if r.get("draft") or not re.match(r"^v\d+(\.\d+)*$", r.get("tag_name", "")):
            continue
        version = r["tag_name"][1:]
        res = {}
        for ed, _nom in EDITIONS:
            base = f"NounoursOS-{ed}-{version}-amd64.iso"
            morceaux, sha = [], None
            for a in r.get("assets", []):
                n = a["name"]
                if n == base:
                    morceaux = [(0, a["browser_download_url"], a["size"])]
                elif re.fullmatch(re.escape(base) + r"\.part(\d+)", n):
                    morceaux.append((int(n.rsplit("part", 1)[1]), a["browser_download_url"], a["size"]))
                elif n == base + ".sha256":
                    sha = a["browser_download_url"]
            if morceaux and sha:
                morceaux.sort()
                res[ed] = {"version": version, "nom": base, "sha256_url": sha,
                           "morceaux": [(u, t) for _i, u, t in morceaux], "taille": sum(t for _i, _u, t in morceaux)}
        if res:
            return res
    raise ErreurCle("Aucune version de NounoursOS publiée n'a été trouvée.")


def telecharger(info, progression=None, arret=None):
    """Télécharge (ou reprend du cache) l'ISO et vérifie son SHA-256 ; renvoie son chemin."""
    os.makedirs(CACHE, exist_ok=True)
    cible = os.path.join(CACHE, info["nom"])
    with urllib.request.urlopen(urllib.request.Request(info["sha256_url"], headers={"User-Agent": "NounoursOS"}),
                                timeout=30) as r:
        attendu = r.read(4096).decode().split()[0].lower()
    if not re.fullmatch(r"[0-9a-f]{64}", attendu):
        raise ErreurCle("Empreinte de l'ISO illisible.")
    if os.path.exists(cible) and os.path.getsize(cible) == info["taille"]:
        if progression:
            progression(0, info["taille"], "Vérification de l'ISO déjà téléchargée…")
        if _sha256(cible, arret) == attendu:
            return cible
    h = hashlib.sha256()
    fait = 0
    tmp = cible + ".partiel"
    with open(tmp, "wb") as f:
        for url, _t in info["morceaux"]:
            req = urllib.request.Request(url, headers={"User-Agent": "NounoursOS"})
            with urllib.request.urlopen(req, timeout=60) as r:
                while True:
                    if arret and arret():
                        raise ErreurCle("Téléchargement annulé.")
                    bloc = r.read(1024 * 1024)
                    if not bloc:
                        break
                    f.write(bloc)
                    h.update(bloc)
                    fait += len(bloc)
                    if progression:
                        progression(fait, info["taille"], "Téléchargement de NounoursOS…")
    if h.hexdigest() != attendu:
        os.remove(tmp)
        raise ErreurCle("L'ISO téléchargée est abîmée (empreinte différente) : réessayez.")
    os.replace(tmp, cible)
    return cible


def _sha256(chemin, arret=None):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(4 * 1024 * 1024), b""):
            if arret and arret():
                raise ErreurCle("Annulé.")
            h.update(bloc)
    return h.hexdigest()


def _disque_systeme():
    """Noms des disques qui portent / , /boot ou /home (jamais proposés)."""
    res = set()
    for point in ("/", "/boot", "/boot/efi", "/home"):
        try:
            src = subprocess.run(["findmnt", "-nvo", "SOURCE", point], capture_output=True, text=True,
                                 timeout=5).stdout.strip()
            if not src.startswith("/dev/"):
                continue
            parents = subprocess.run(["lsblk", "-nslo", "NAME,TYPE", src], capture_output=True, text=True,
                                     timeout=5).stdout.split("\n")
            for l in parents:
                c = l.split()
                if len(c) == 2 and c[1] == "disk":
                    res.add(c[0])
        except (OSError, subprocess.TimeoutExpired):
            pass
    return res


def cles():
    """[{chemin, nom, taille, montee}] des clés USB branchées."""
    try:
        r = subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,SIZE,TYPE,TRAN,RM,HOTPLUG,MODEL,VENDOR,MOUNTPOINTS"],
                           capture_output=True, text=True, timeout=10)
        disques = json.loads(r.stdout).get("blockdevices", [])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    systeme = _disque_systeme()
    res = []
    for d in disques:
        if d.get("type") != "disk" or d.get("tran") != "usb" or d["name"] in systeme:
            continue
        taille = int(d.get("size") or 0)
        if not TAILLE_MIN <= taille <= TAILLE_MAX:
            continue
        points = [p for p in (d.get("mountpoints") or []) if p]
        for c in d.get("children") or []:
            points += [p for p in (c.get("mountpoints") or []) if p]
        nom = " ".join(x for x in ((d.get("vendor") or "").strip(), (d.get("model") or "").strip()) if x) or "Clé USB"
        res.append({"chemin": d["path"], "nom": nom, "taille": taille, "montee": points})
    return res


def taille_lisible(o):
    return f"{o / 10 ** 9:.0f} Go" if o >= 10 ** 9 else f"{o / 10 ** 6:.0f} Mo"


def commande_ecriture(disque, iso):
    return ["pkexec", "/usr/libexec/nounoursos/nounoursos-root-helper", "cle-usb", "ecrire", disque, iso]
