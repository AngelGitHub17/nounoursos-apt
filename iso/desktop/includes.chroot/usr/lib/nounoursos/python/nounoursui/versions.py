"""Versions précédentes d'un fichier (clic droit dans Dolphin), sans Qt.

Sources :
  - la Capsule temporelle (copies horaires du dossier personnel, liens durs) : <instantané>/<chemin relatif> ;
  - les instantanés système de snapper (fichiers hors du dossier personnel) : /.snapshots/N/snapshot/<chemin>.
Les copies identiques (même inode grâce aux liens durs, ou même taille et même date) ne sont montrées qu'une fois.
"""
import calendar
import os
import re
import shutil
import subprocess
import time

from . import capsule

SNAPPER = os.environ.get("NOUNOURSOS_SNAPSHOTS", "/.snapshots")


def _capsule(chemin):
    maison = os.path.realpath(os.path.expanduser("~"))
    if not chemin.startswith(maison + os.sep):
        return []
    rel = os.path.relpath(chemin, maison)
    out = []
    for t, dossier in capsule.liste():
        v = os.path.join(dossier, rel)
        if os.path.isfile(v):
            out.append({"date": t, "source": "Capsule temporelle", "chemin": v})
    return out


def _snapper(chemin):
    if chemin.startswith(os.path.realpath(os.path.expanduser("~")) + os.sep) or not os.path.isdir(SNAPPER):
        return []
    out = []
    for n in os.listdir(SNAPPER):
        if not n.isdigit():
            continue
        v = os.path.join(SNAPPER, n, "snapshot") + chemin
        if not os.path.isfile(v):
            continue
        t = os.path.getmtime(os.path.join(SNAPPER, n))
        try:
            with open(os.path.join(SNAPPER, n, "info.xml"), encoding="utf-8") as f:
                m = re.search(r"<date>([^<]+)</date>", f.read())
            if m:
                t = calendar.timegm(time.strptime(m.group(1), "%Y-%m-%d %H:%M:%S"))   # snapper écrit en UTC
        except (OSError, ValueError):
            pass
        out.append({"date": t, "source": "Instantané du système", "chemin": v})
    return out


def versions(chemin):
    """Versions différentes de la version actuelle, de la plus récente à la plus ancienne."""
    chemin = os.path.realpath(chemin)
    try:
        actuel = os.stat(chemin)
        vus = {(actuel.st_dev, actuel.st_ino), (actuel.st_size, int(actuel.st_mtime))}
    except OSError:
        vus = set()                      # fichier supprimé : toutes les versions comptent
    res = []
    for v in sorted(_capsule(chemin) + _snapper(chemin), key=lambda v: -v["date"]):
        try:
            st = os.stat(v["chemin"])
        except OSError:
            continue
        cles = {(st.st_dev, st.st_ino), (st.st_size, int(st.st_mtime))}
        if cles & vus:
            continue
        vus |= cles
        v.update(taille=st.st_size, modifie=st.st_mtime)
        res.append(v)
    return res


def libelle_date(t):
    j = time.localtime(t)
    aujourd_hui = time.localtime()
    if j[:3] == aujourd_hui[:3]:
        return time.strftime("Aujourd'hui à %H:%M", j)
    if j[:3] == time.localtime(time.time() - 86400)[:3]:
        return time.strftime("Hier à %H:%M", j)
    mois = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
            "novembre", "décembre"]
    return f"{j.tm_mday} {mois[j.tm_mon - 1]} {j.tm_year} à {j.tm_hour:02d}:{j.tm_min:02d}"


def copie_a_cote(version, chemin):
    """Copie la version à côté du fichier : « Rapport (version du 3 décembre 2026 14h05).odt »."""
    base, ext = os.path.splitext(chemin)
    j = time.localtime(version["date"])
    cible = f"{base} (version du {time.strftime('%d-%m-%Y %Hh%M', j)}){ext}"
    n = 2
    while os.path.exists(cible):
        cible = f"{base} (version du {time.strftime('%d-%m-%Y %Hh%M', j)}) {n}{ext}"
        n += 1
    shutil.copy2(version["chemin"], cible)
    return cible


def restaurer(version, chemin):
    """Remplace le fichier par la version ; l'actuel part à la corbeille (rien n'est perdu)."""
    if os.path.exists(chemin):
        r = subprocess.run(["gio", "trash", chemin], capture_output=True) if shutil.which("gio") else None
        if r is None or r.returncode != 0:
            # sans corbeille : on garde l'actuel à côté
            os.replace(chemin, chemin + ".avant-restauration")
    shutil.copy2(version["chemin"], chemin)
    return chemin
