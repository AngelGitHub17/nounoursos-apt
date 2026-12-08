"""Fichiers en double : retrouver les copies identiques et libérer de la place.

Trois passes pour rester rapide : même taille, puis mêmes premiers 64 Kio, puis même SHA-256 complet.
Les liens durs (la Capsule temporelle en fait beaucoup) ne comptent pas comme des doubles : ils ne
prennent pas de place en plus. Les copies partent à la Corbeille, jamais supprimées directement.
"""
import hashlib
import os
import subprocess

MAISON = os.path.expanduser("~")
TAILLE_MIN = 1024 * 1024
BLOC = 64 * 1024
# Dossiers que l'on ne parcourt jamais (caches, applications, sauvegardes)
IGNORES = {".cache", ".local/share/Trash", ".local/share/flatpak", ".var", ".steam", ".local/share/Steam",
           ".wine", "snap", "node_modules", ".git", "Capsule", ".capsule", "WinBoat"}


def _telechargements():
    try:
        r = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=3)
        if r.stdout.strip():
            return r.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return os.path.join(MAISON, "Téléchargements")


def _empreinte(chemin, partielle):
    h = hashlib.sha256()
    try:
        with open(chemin, "rb") as f:
            if partielle:
                h.update(f.read(BLOC))
            else:
                for bloc in iter(lambda: f.read(1024 * 1024), b""):
                    h.update(bloc)
    except OSError:
        return None
    return h.hexdigest()


def _parcourir(dossiers, taille_min, arret):
    vus = set()
    for base in dossiers:
        for racine, sous, fichiers in os.walk(base):
            if arret and arret():
                return
            rel = os.path.relpath(racine, MAISON)
            sous[:] = [d for d in sous if not d.startswith(".")]
            sous[:] = [d for d in sous if d not in IGNORES and os.path.normpath(os.path.join(rel, d)) not in IGNORES]
            for f in fichiers:
                p = os.path.join(racine, f)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                if not (st.st_mode & 0o170000 == 0o100000) or st.st_size < taille_min:
                    continue
                cle = (st.st_dev, st.st_ino)
                if cle in vus:          # lien dur : même fichier, aucune place perdue
                    continue
                vus.add(cle)
                yield p, st.st_size, st.st_mtime


def chercher(dossiers=None, taille_min=TAILLE_MIN, progression=None, arret=None):
    """[{taille, perdu, fichiers: [{chemin, date, garder}]}] trié par place perdue."""
    dossiers = dossiers or [MAISON]
    par_taille = {}
    n = 0
    for p, taille, date in _parcourir(dossiers, taille_min, arret):
        par_taille.setdefault(taille, []).append((p, date))
        n += 1
        if progression and n % 500 == 0:
            progression(f"{n} fichiers parcourus…")
    candidats = [(t, l) for t, l in par_taille.items() if len(l) > 1]
    groupes = []
    total = len(candidats)
    for i, (taille, liste) in enumerate(candidats):
        if arret and arret():
            break
        if progression and i % 20 == 0:
            progression(f"Comparaison : {i} sur {total}…")
        for partielle in (True, False):
            paquets = {}
            for p, date in liste:
                e = _empreinte(p, partielle)
                if e:
                    paquets.setdefault(e, []).append((p, date))
            liste = [x for l in paquets.values() if len(l) > 1 for x in l]
            if partielle:
                continue
            for l in paquets.values():
                if len(l) > 1:
                    groupes.append(_groupe(taille, l))
    groupes.sort(key=lambda g: -g["perdu"])
    return groupes


def _groupe(taille, liste):
    """Celui que l'on garde : hors Téléchargements de préférence, puis le plus ancien, puis le chemin le plus court."""
    tele = _telechargements().rstrip("/") + "/"
    ordre = sorted(liste, key=lambda x: (x[0].startswith(tele), x[1], len(x[0]), x[0]))
    return {"taille": taille, "perdu": taille * (len(ordre) - 1),
            "fichiers": [{"chemin": p, "date": d, "garder": i == 0} for i, (p, d) in enumerate(ordre)]}


def taille_lisible(o):
    for unite, f in (("Go", 1024 ** 3), ("Mo", 1024 ** 2), ("Ko", 1024)):
        if o >= f:
            return f"{o / f:.1f} {unite}".replace(".", ",").replace(",0 ", " ")
    return f"{o} octets"


def corbeille(chemins):
    """Envoie à la Corbeille ; renvoie (nombre envoyé, échecs)."""
    ok, echecs = 0, []
    for p in chemins:
        try:
            r = subprocess.run(["gio", "trash", "--", p], capture_output=True, text=True, timeout=30)
            if r.returncode == 0:
                ok += 1
            else:
                echecs.append(p)
        except (OSError, subprocess.TimeoutExpired):
            echecs.append(p)
    return ok, echecs


def main(argv=None):
    import sys
    argv = sys.argv[1:] if argv is None else argv
    groupes = chercher(argv or None, progression=lambda m: print(m, file=sys.stderr))
    for g in groupes:
        print(f"{taille_lisible(g['taille'])} × {len(g['fichiers'])}")
        for f in g["fichiers"]:
            print(("  garder  " if f["garder"] else "  copie   ") + f["chemin"])
    print(f"Place à récupérer : {taille_lisible(sum(g['perdu'] for g in groupes))}")
    return 0
