"""Rangement automatique du dossier Téléchargements.

  - Les fichiers qui n'ont pas servi depuis N jours partent à la Corbeille (récupérables) ;
  - en option, les autres sont rangés par type dans des sous-dossiers (Images, Documents…).
Réglages : ~/.config/nounoursos/rangement.conf (désactivé par défaut). Lancé chaque jour par
nounoursos-rangement.timer. Les téléchargements en cours ne sont jamais touchés. N'importe pas Qt.
"""
import os
import shutil
import subprocess
import time

CONF = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos",
                    "rangement.conf")
DEFAUTS = {"active": "false", "jours": "30", "trier": "false"}
EN_COURS = (".part", ".crdownload", ".download", ".partial", ".opdownload", ".!qb", ".tmp")
TYPES = {
    "Images": (".jpg", ".jpeg", ".png", ".gif", ".webp", ".heic", ".heif", ".avif", ".bmp", ".svg", ".tif", ".tiff"),
    "Vidéos": (".mp4", ".mkv", ".webm", ".mov", ".avi", ".m4v", ".wmv", ".flv"),
    "Musique": (".mp3", ".flac", ".ogg", ".opus", ".wav", ".m4a", ".aac"),
    "Documents": (".pdf", ".odt", ".ods", ".odp", ".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".txt",
                  ".md", ".rtf", ".csv", ".epub"),
    "Archives": (".zip", ".tar", ".gz", ".xz", ".zst", ".bz2", ".7z", ".rar", ".tgz"),
    "Programmes": (".deb", ".appimage", ".flatpakref", ".exe", ".msi", ".sh", ".run", ".jar", ".iso"),
}
SOUS_DOSSIERS = set(TYPES)


def lire_conf():
    d = dict(DEFAUTS)
    try:
        with open(CONF, encoding="utf-8") as f:
            for l in f:
                if "=" in l:
                    k, v = l.strip().split("=", 1)
                    d[k.strip()] = v.strip()
    except OSError:
        pass
    return d


def ecrire_conf(d):
    os.makedirs(os.path.dirname(CONF), exist_ok=True)
    with open(CONF, "w", encoding="utf-8") as f:
        for k in DEFAUTS:
            f.write(f"{k}={d.get(k, DEFAUTS[k])}\n")


def dossier():
    try:
        d = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=3).stdout.strip()
        if d and d != os.path.expanduser("~") and os.path.isdir(d):
            return d
    except (OSError, subprocess.TimeoutExpired):
        pass
    for n in ("Téléchargements", "Downloads"):
        d = os.path.expanduser("~/" + n)
        if os.path.isdir(d):
            return d
    return None


def _dernier_usage(chemin):
    """Dernière fois que le fichier (ou un fichier du dossier) a servi."""
    try:
        st = os.stat(chemin)
    except OSError:
        return time.time()
    t = max(st.st_mtime, st.st_atime, st.st_ctime)
    if os.path.isdir(chemin):
        for racine, _ds, fs in os.walk(chemin):
            for f in fs[:500]:
                try:
                    s = os.stat(os.path.join(racine, f))
                    t = max(t, s.st_mtime, s.st_atime)
                except OSError:
                    pass
    return t


def _en_cours(nom):
    return nom.lower().endswith(EN_COURS) or nom.startswith(".")


def _taille(chemin):
    if os.path.isfile(chemin):
        return os.path.getsize(chemin)
    total = 0
    for racine, _ds, fs in os.walk(chemin):
        for f in fs:
            try:
                total += os.path.getsize(os.path.join(racine, f))
            except OSError:
                pass
    return total


def anciens(jours, racine=None, maintenant=None):
    """[(chemin, taille)] de ce qui n'a pas servi depuis `jours` jours (sous-dossiers de tri compris)."""
    racine = racine or dossier()
    if not racine:
        return []
    limite = (maintenant or time.time()) - int(jours) * 86400
    res = []

    def examiner(d, profondeur):
        try:
            noms = os.listdir(d)
        except OSError:
            return
        for n in noms:
            p = os.path.join(d, n)
            if _en_cours(n):
                continue
            if profondeur == 0 and n in SOUS_DOSSIERS and os.path.isdir(p):
                examiner(p, 1)                     # on regarde dans nos dossiers de tri
                continue
            if _dernier_usage(p) < limite:
                res.append((p, _taille(p)))
    examiner(racine, 0)
    return res


def a_la_corbeille(chemin):
    try:
        return subprocess.run(["gio", "trash", chemin], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _libre(cible):
    if not os.path.exists(cible):
        return cible
    base, ext = os.path.splitext(cible)
    i = 2
    while os.path.exists(f"{base} ({i}){ext}"):
        i += 1
    return f"{base} ({i}){ext}"


def trier(racine=None, maintenant=None):
    """Range par type les fichiers posés à la racine des Téléchargements depuis plus d'une heure."""
    racine = racine or dossier()
    if not racine:
        return 0
    n = 0
    for nom in os.listdir(racine):
        p = os.path.join(racine, nom)
        if not os.path.isfile(p) or _en_cours(nom):
            continue
        if (maintenant or time.time()) - os.path.getmtime(p) < 3600:
            continue                               # tout juste téléchargé : on le laisse sous la main
        ext = os.path.splitext(nom)[1].lower()
        for sous, exts in TYPES.items():
            if ext in exts:
                os.makedirs(os.path.join(racine, sous), exist_ok=True)
                shutil.move(p, _libre(os.path.join(racine, sous, nom)))
                n += 1
                break
    return n


def ranger(conf=None, racine=None, maintenant=None):
    """Applique les réglages. Renvoie (nombre mis à la corbeille, octets libérés, nombre triés)."""
    conf = conf or lire_conf()
    partis, octets = 0, 0
    for p, t in anciens(conf.get("jours", 30), racine, maintenant):
        if a_la_corbeille(p):
            partis += 1
            octets += t
    tries = trier(racine, maintenant) if conf.get("trier") == "true" else 0
    return partis, octets, tries
