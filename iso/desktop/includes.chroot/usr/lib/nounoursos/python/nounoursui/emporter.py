"""Exporter / importer mon NounoursOS : tout son bureau dans un seul fichier « .nounours ».

On l'emporte sur une clé USB vers un autre ordinateur (ou on le garde avant de réinstaller) :
apparence, thème, barre et widgets, raccourcis, applications par défaut, réglages NounoursOS,
fond d'écran et liste des applications installées. Jamais de mot de passe ni de jeton de compte.
L'import garde d'abord une copie des réglages actuels, pour pouvoir revenir en arrière.
"""
import datetime as dt
import io
import json
import os
import shutil
import socket
import tarfile
import time

MAISON = os.path.expanduser("~")
CONFIG = os.environ.get("XDG_CONFIG_HOME", os.path.join(MAISON, ".config"))
DONNEES = os.environ.get("XDG_DATA_HOME", os.path.join(MAISON, ".local/share"))
ETAT = os.environ.get("XDG_STATE_HOME", os.path.join(MAISON, ".local/state"))
FORMAT = 1
EXTENSION = ".nounours"

# Réglages KDE et GTK emportés (fichiers de ~/.config)
CONFIG_KDE = [
    "kdeglobals", "kwinrc", "kglobalshortcutsrc", "khotkeysrc", "plasma-org.kde.plasma.desktop-appletsrc",
    "plasmashellrc", "plasmarc", "kscreenlockerrc", "ksplashrc", "kcminputrc", "kxkbrc", "kaccessrc",
    "plasmanotifyrc", "powerdevilrc", "powermanagementprofilesrc", "breezerc", "klaunchrc", "krunnerrc",
    "dolphinrc", "konsolerc", "katerc", "kwriterc", "gwenviewrc", "okularpartrc", "spectaclerc", "arkrc",
    "kded5rc", "kded6rc", "baloofilerc", "mimeapps.list", "Kvantum/kvantum.kvconfig",
    "gtk-3.0/settings.ini", "gtk-4.0/settings.ini", "fontconfig/fonts.conf",
]
# Dossiers de ~/.local/share emportés (thèmes et profils que l'on a créés soi-même)
DONNEES_KDE = ["konsole", "color-schemes", "plasma/look-and-feel", "kxmlgui5", "aurorae/themes"]
# Jamais exportés depuis ~/.config/nounoursos : compte, jetons, états propres à la machine
EXCLUS_NOUNOURSOS = {"compte.json", "synchro.json", "winboat-applis.json", "installation-windows.json"}
MOTS_SECRETS = ("jeton", "token", "secret", "motdepasse", "password", "cle-")
TAILLE_MAX_FICHIER = 20 * 1024 ** 2


class ErreurEmport(Exception):
    pass


def _secret(nom):
    n = nom.lower()
    return any(m in n for m in MOTS_SECRETS)


def _elements():
    """[(chemin absolu, nom dans l'archive)] de ce qui part dans l'export."""
    res = []
    for rel in CONFIG_KDE:
        p = os.path.join(CONFIG, rel)
        if os.path.isfile(p) and not os.path.islink(p):
            res.append((p, "config/" + rel))
    nou = os.path.join(CONFIG, "nounoursos")
    for racine, dossiers, fichiers in os.walk(nou):
        dossiers[:] = [d for d in dossiers if not d.startswith(".") and not _secret(d)]
        for f in fichiers:
            p = os.path.join(racine, f)
            rel = os.path.relpath(p, nou)
            if f in EXCLUS_NOUNOURSOS or _secret(f) or f.startswith(".") or os.path.islink(p):
                continue
            if os.path.getsize(p) <= TAILLE_MAX_FICHIER:
                res.append((p, "nounoursos/" + rel))
    for rel in DONNEES_KDE:
        base = os.path.join(DONNEES, rel)
        for racine, _d, fichiers in os.walk(base):
            for f in fichiers:
                p = os.path.join(racine, f)
                if not os.path.islink(p) and os.path.getsize(p) <= TAILLE_MAX_FICHIER:
                    res.append((p, "local/" + os.path.relpath(p, DONNEES)))
    return res


def fond_actuel():
    """Le fond d'écran choisi, s'il s'agit d'une image à soi (ceux du système existent déjà ailleurs)."""
    try:
        from .synchro import fond_actuel as systeme
        if systeme():
            return None
    except Exception:
        pass
    import subprocess
    try:
        r = subprocess.run(["kreadconfig6", "--file", "plasma-org.kde.plasma.desktop-appletsrc", "--group",
                            "Containments", "--group", "1", "--group", "Wallpaper", "--group", "org.kde.image",
                            "--group", "General", "--key", "Image"], capture_output=True, text=True, timeout=5)
        f = r.stdout.strip().removeprefix("file://")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return f if f.startswith(MAISON + "/") and os.path.isfile(f) and os.path.getsize(f) <= TAILLE_MAX_FICHIER \
        else None


def applications():
    """[{nom, apt|flatpak}] : les applications du menu installées sur cette machine."""
    from . import recuperation as R
    res = []
    for nom, origine, ident in R._applis_linux({"systeme_racine": "/", "base": MAISON}):
        if origine == "apt":
            paquet = ident.split("|")[0]
            if not paquet.startswith("nounoursos"):
                res.append({"nom": nom, "apt": paquet})
        elif origine == "flatpak":
            res.append({"nom": nom, "flatpak": ident})
    vus, uniques = set(), []
    for a in res:
        cle = a.get("apt") or a.get("flatpak")
        if cle not in vus:
            vus.add(cle)
            uniques.append(a)
    return uniques


def nom_par_defaut():
    return f"Mon NounoursOS {socket.gethostname()} {dt.date.today().isoformat()}{EXTENSION}"


def _version_systeme():
    try:
        with open("/etc/os-release") as f:
            for l in f:
                if l.startswith("PRETTY_NAME="):
                    return l.split("=", 1)[1].strip().strip('"')
    except OSError:
        pass
    return "NounoursOS"


def _ajouter_json(tar, nom, donnees):
    b = json.dumps(donnees, ensure_ascii=False, indent=1).encode()
    info = tarfile.TarInfo(nom)
    info.size, info.mtime, info.mode = len(b), int(time.time()), 0o644
    tar.addfile(info, io.BytesIO(b))


def exporter(chemin, avec_applis=True, avec_fond=True):
    """Écrit l'archive ; renvoie le manifeste."""
    if not chemin.endswith(EXTENSION):
        chemin += EXTENSION
    elements = _elements()
    fond = fond_actuel() if avec_fond else None
    applis = applications() if avec_applis else []
    manifeste = {"format": FORMAT, "systeme": _version_systeme(), "machine": socket.gethostname(),
                 "date": dt.datetime.now().isoformat(timespec="seconds"), "fichiers": len(elements),
                 "fond": ("fond/" + os.path.basename(fond)) if fond else None, "applications": applis}
    tmp = chemin + ".partiel"
    with tarfile.open(tmp, "w:gz") as tar:
        _ajouter_json(tar, "manifeste.json", manifeste)
        for p, nom in elements:
            tar.add(p, arcname=nom, recursive=False)
        if fond:
            tar.add(fond, arcname=manifeste["fond"], recursive=False)
    os.chmod(tmp, 0o600)
    os.replace(tmp, chemin)
    manifeste["chemin"] = chemin
    return manifeste


def _membres_surs(tar):
    """Uniquement des fichiers ordinaires, sous les dossiers attendus, sans « .. » ni chemin absolu."""
    ok = []
    for m in tar.getmembers():
        n = m.name
        if not m.isfile() or n.startswith("/") or ".." in n.split("/") or "\\" in n:
            continue
        if n == "manifeste.json" or n.split("/")[0] in ("config", "nounoursos", "local", "fond"):
            if n.startswith("nounoursos/") and (os.path.basename(n) in EXCLUS_NOUNOURSOS or _secret(n)):
                continue
            if m.size <= TAILLE_MAX_FICHIER:
                ok.append(m)
    return ok


def lire(chemin):
    """Le manifeste d'un export, ou ErreurEmport si le fichier n'en est pas un."""
    try:
        with tarfile.open(chemin, "r:gz") as tar:
            f = tar.extractfile("manifeste.json")
            m = json.load(f)
    except (OSError, KeyError, tarfile.TarError, ValueError, AttributeError):
        raise ErreurEmport("Ce fichier n'est pas un export de NounoursOS.")
    if not isinstance(m, dict) or m.get("format", 0) > FORMAT:
        raise ErreurEmport("Cet export vient d'une version plus récente de NounoursOS : mettez d'abord à jour.")
    return m


def _destination(nom):
    tete, _, reste = nom.partition("/")
    return {"config": os.path.join(CONFIG, reste), "nounoursos": os.path.join(CONFIG, "nounoursos", reste),
            "local": os.path.join(DONNEES, reste),
            "fond": os.path.join(DONNEES, "wallpapers", reste)}.get(tete)


def sauvegarder_actuel():
    """Copie des réglages qui vont être remplacés (~/.local/state/nounoursos/avant-import-….tar.gz)."""
    d = os.path.join(ETAT, "nounoursos")
    os.makedirs(d, exist_ok=True)
    chemin = os.path.join(d, f"avant-import-{dt.datetime.now():%Y%m%d-%H%M%S}.tar.gz")
    with tarfile.open(chemin, "w:gz") as tar:
        _ajouter_json(tar, "manifeste.json", {"format": FORMAT, "systeme": _version_systeme(),
                                              "machine": socket.gethostname(), "sauvegarde": True,
                                              "date": dt.datetime.now().isoformat(timespec="seconds"),
                                              "applications": []})
        for p, nom in _elements():
            tar.add(p, arcname=nom, recursive=False)
    os.chmod(chemin, 0o600)
    return chemin


def importer(chemin):
    """Remet les réglages en place. Renvoie (manifeste, sauvegarde, applications à installer)."""
    m = lire(chemin)
    sauvegarde = sauvegarder_actuel()
    with tarfile.open(chemin, "r:gz") as tar:
        for membre in _membres_surs(tar):
            if membre.name == "manifeste.json":
                continue
            dest = _destination(membre.name)
            if not dest:
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            src = tar.extractfile(membre)
            tmp = dest + ".import"
            with open(tmp, "wb") as f:
                shutil.copyfileobj(src, f)
            if os.path.islink(dest):
                os.unlink(dest)
            os.replace(tmp, dest)
    if m.get("fond"):
        fond = _destination(m["fond"])
        if fond and os.path.isfile(fond):
            from . import recuperation as R
            R.appliquer_fond(fond)
    return m, sauvegarde, a_installer(m)


def a_installer(manifeste):
    """Les applications de l'export absentes de cette machine (et qui existent ici)."""
    from . import recuperation as R
    debs, fps = R._installes()
    res = []
    for a in manifeste.get("applications") or []:
        if not isinstance(a, dict):
            continue
        if a.get("apt") and a["apt"] not in debs and R._existe_dans_debian(a["apt"]):
            res.append({"nom": a.get("nom") or a["apt"], "apt": a["apt"]})
        elif a.get("flatpak") and a["flatpak"] not in fps:
            res.append({"nom": a.get("nom") or a["flatpak"], "flatpak": a["flatpak"]})
    return res


def recharger_bureau():
    """Fait relire les réglages au bureau sans fermer la session (le reste à la prochaine connexion)."""
    import subprocess
    for cmd in (["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"],
                ["dbus-send", "--session", "--type=signal", "/KGlobalSettings", "org.kde.KGlobalSettings.notifyChange",
                 "int32:0", "int32:0"]):
        try:
            subprocess.run(cmd, capture_output=True, timeout=10)
        except (OSError, subprocess.TimeoutExpired):
            pass


def main(argv=None):
    import sys
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) >= 1 and argv[0] == "exporter":
        m = exporter(argv[1] if len(argv) > 1 else os.path.join(MAISON, nom_par_defaut()))
        print(f"Exporté : {m['chemin']} ({m['fichiers']} réglages, {len(m['applications'])} applications)")
        return 0
    if len(argv) == 2 and argv[0] in ("lire", "importer"):
        try:
            if argv[0] == "lire":
                m = lire(argv[1])
                print(json.dumps({k: v for k, v in m.items() if k != "applications"}, ensure_ascii=False))
                print(f"{len(m.get('applications') or [])} applications")
                return 0
            m, sauvegarde, manque = importer(argv[1])
        except ErreurEmport as e:
            print(e, file=sys.stderr)
            return 1
        recharger_bureau()
        print(f"Importé depuis « {m.get('machine')} ». Ancienne configuration gardée dans {sauvegarde}.")
        for a in manque:
            print("À installer :", a["nom"], f"({a.get('apt') or a.get('flatpak')})")
        return 0
    print("usage : nounoursos-emporter exporter [fichier.nounours] | lire <fichier> | importer <fichier>",
          file=sys.stderr)
    return 2
