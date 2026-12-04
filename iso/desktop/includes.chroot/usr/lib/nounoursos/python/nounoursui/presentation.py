"""Mode présentation : ni notification, ni écran de veille, ni mise en veille.

Pour présenter, regarder un film avec des amis ou faire un live. Une unité utilisateur
« nounoursos-presentation » garde l'inhibition (kde-inhibit, vue par Plasma et par l'écran de
veille NounoursOS) ; « Ne pas déranger » passe par Concentration. N'importe pas Qt.
"""
import json
import os
import shutil
import subprocess

from . import concentration as C

UNITE = "nounoursos-presentation"
ETAT = os.path.join(C.CONFIG_DIR, "presentation.json")


def _run(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None


def actif():
    r = _run(["systemctl", "--user", "is-active", UNITE])
    return bool(r and r.stdout.strip() == "active")


def activer():
    # Se souvenir de « Ne pas déranger » pour le remettre tel quel ensuite
    os.makedirs(C.CONFIG_DIR, exist_ok=True)
    with open(ETAT, "w", encoding="utf-8") as f:
        json.dump({"ndp_avant": C.lire()["ndp"]}, f)
    C.ne_pas_deranger(True)
    if shutil.which("kde-inhibit"):
        garde = ["kde-inhibit", "--power", "--screenSaver", "sleep", "infinity"]
    else:
        garde = ["systemd-inhibit", "--what=idle:sleep", "--who=NounoursOS", "--why=Mode présentation",
                 "sleep", "infinity"]
    r = _run(["systemd-run", "--user", f"--unit={UNITE}", "--description=Mode présentation", *garde])
    return bool(r and r.returncode == 0)


def desactiver():
    _run(["systemctl", "--user", "stop", UNITE])
    try:
        with open(ETAT, encoding="utf-8") as f:
            avant = json.load(f).get("ndp_avant", False)
        os.unlink(ETAT)
    except (OSError, ValueError):
        avant = False
    C.ne_pas_deranger(avant)


def basculer():
    if actif():
        desactiver()
        return False
    activer()
    return True
