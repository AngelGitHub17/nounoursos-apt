"""Économiseur de batterie : mode économie d'énergie automatique sous un seuil (sans Qt).

Toutes les 2 minutes (minuteur utilisateur) : sur batterie et sous le seuil (20 % par défaut), le profil
« power-saver » est activé et une notification le dit ; dès que l'ordinateur est branché, le profil
d'avant revient. Réglages : economie.conf (actif, seuil). État : ~/.local/state/nounoursos/economie.json.
"""
import glob
import json
import os
import subprocess

SYS = os.environ.get("NOUNOURSOS_SYSFS", "/sys")
ETAT = os.path.join(os.environ.get("XDG_STATE_HOME", os.path.expanduser("~/.local/state")), "nounoursos",
                    "economie.json")


def batterie():
    """(pourcentage, sur_batterie) ou None sans batterie."""
    for b in sorted(glob.glob(os.path.join(SYS, "class/power_supply/BAT*"))):
        try:
            cap = int(open(os.path.join(b, "capacity")).read().strip())
            statut = open(os.path.join(b, "status")).read().strip()
        except (OSError, ValueError):
            continue
        return cap, statut == "Discharging"
    return None


def profil():
    try:
        return subprocess.run(["powerprofilesctl", "get"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def choisir_profil(p):
    try:
        return subprocess.run(["powerprofilesctl", "set", p], capture_output=True, timeout=10).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def _lire_etat():
    try:
        return json.load(open(ETAT))
    except (OSError, ValueError):
        return {}


def _ecrire_etat(e):
    os.makedirs(os.path.dirname(ETAT), exist_ok=True)
    with open(ETAT, "w") as f:
        json.dump(e, f)


def notifier(titre, texte):
    try:
        subprocess.Popen(["notify-send", "-a", "Économiseur de batterie", "-i", "battery-caution", titre, texte])
    except OSError:
        pass


def verifier(seuil=20, actif=True):
    """Renvoie ce qui a été fait : rien, active, retabli."""
    b = batterie()
    e = _lire_etat()
    if not b:
        return "rien"
    pourcent, sur_batterie = b
    if e.get("actif") and (not sur_batterie or not actif):
        choisir_profil(e.get("avant") or "balanced")
        _ecrire_etat({})
        if sur_batterie is False:
            notifier("Ordinateur branché", "Le mode économie d'énergie est désactivé.")
        return "retabli"
    if actif and sur_batterie and pourcent <= seuil and not e.get("actif"):
        avant = profil()
        if avant == "power-saver":
            return "rien"                      # déjà choisi à la main : on n'y touche pas
        if choisir_profil("power-saver"):
            _ecrire_etat({"actif": True, "avant": avant or "balanced"})
            notifier(f"Batterie à {pourcent} %", "Mode économie d'énergie activé jusqu'au branchement : "
                                                  "processeur plus calme, écran moins lumineux.")
            return "active"
    return "rien"


def main():
    import sys
    sys.path.insert(0, os.environ.get("NOUNOURSOS_PY", "/usr/lib/nounoursos/python"))
    from nounoursui import read_conf
    c = read_conf("economie.conf", {"actif": "true", "seuil": "20"})
    try:
        seuil = max(5, min(60, int(c.get("seuil", "20"))))
    except ValueError:
        seuil = 20
    print(verifier(seuil, c.get("actif") == "true"))
    return 0
