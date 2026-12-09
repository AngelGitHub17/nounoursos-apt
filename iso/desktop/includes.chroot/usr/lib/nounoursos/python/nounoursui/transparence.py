"""Transparence des fenêtres : fond des applications translucide, flouté par KWin (effet verre).

Kvantum sait le faire (translucent_windows + blurring) : on pose dans le compte une variante du style
Kvantum NounoursOS actif, « <Style>Transparent », et kvantum.kvconfig la désigne. Réappliqué après chaque
changement de thème (themes.py). Les applis NounoursOS lisent le niveau pour éclaircir leur propre fond.
Réglage : apparence.conf, clé « transparence » = aucune | legere | forte. N'importe pas Qt.
"""
import configparser
import os
import re
import shutil
import subprocess

from . import read_conf, write_conf

NIVEAUX = {"aucune": 0, "legere": 12, "forte": 28}       # reduce_window_opacity de Kvantum (en %)
NOMS = {"aucune": "Aucune", "legere": "Légère", "forte": "Forte"}
SUFFIXE = "Transparent"
SYSTEME = "/usr/share/Kvantum"
CONFIG = os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config"))
KVANTUM = os.path.join(CONFIG, "Kvantum")


def niveau():
    n = read_conf("apparence.conf", {"transparence": "aucune"}).get("transparence", "aucune")
    return n if n in NIVEAUX else "aucune"


def opacite():
    """Opacité du fond des applis NounoursOS (1.0 = opaque)."""
    return 1 - NIVEAUX[niveau()] / 100


def _style_actuel():
    c = configparser.ConfigParser(strict=False, interpolation=None)
    c.read(os.path.join(KVANTUM, "kvantum.kvconfig"))
    return c.get("General", "theme", fallback="")


def _ecrire_theme(nom):
    subprocess.run(["kwriteconfig6", "--file", os.path.join(KVANTUM, "kvantum.kvconfig"), "--group", "General",
                    "--key", "theme", nom], capture_output=True)


def _regler(kv, cle, valeur):
    if re.search(rf"^{cle}=", kv, re.M):
        return re.sub(rf"^{cle}=.*$", f"{cle}={valeur}", kv, flags=re.M)
    return kv.replace("[%General]\n", f"[%General]\n{cle}={valeur}\n", 1)


def appliquer(n=None):
    """Applique le niveau (enregistré, ou celui donné) au style Kvantum actif. Renvoie le style utilisé."""
    n = n or niveau()
    if n not in NIVEAUX:
        raise ValueError(n)
    write_conf("apparence.conf", {"transparence": n})
    base = _style_actuel()
    if base.endswith(SUFFIXE):
        base = base[:-len(SUFFIXE)]
    if not base or not os.path.isdir(os.path.join(SYSTEME, base)):
        return None                          # pas un style Kvantum NounoursOS (thème Rétro…) : rien à faire
    variante = base + SUFFIXE
    dossier = os.path.join(KVANTUM, variante)
    if n == "aucune":
        _ecrire_theme(base)
        shutil.rmtree(dossier, ignore_errors=True)
        return base
    with open(os.path.join(SYSTEME, base, base + ".kvconfig"), encoding="utf-8") as f:
        kv = f.read()
    for cle, valeur in {"composite": "true", "translucent_windows": "true", "blurring": "true",
                        "popup_blurring": "true", "reduce_window_opacity": str(NIVEAUX[n]),
                        "reduce_menu_opacity": str(min(40, NIVEAUX[n] + 10))}.items():
        kv = _regler(kv, cle, valeur)
    os.makedirs(dossier, exist_ok=True)
    with open(os.path.join(dossier, variante + ".kvconfig"), "w", encoding="utf-8") as f:
        f.write(kv)
    svg = os.path.join(dossier, variante + ".svg")
    if os.path.lexists(svg):
        os.remove(svg)
    os.symlink(os.path.join(SYSTEME, base, base + ".svg"), svg)
    _ecrire_theme(variante)
    # Le flou de KWin doit être actif pour que le fond soit flouté et pas seulement transparent
    subprocess.run(["kwriteconfig6", "--file", "kwinrc", "--group", "Plugins", "--key", "blurEnabled", "true"],
                   capture_output=True)
    subprocess.run(["qdbus6", "org.kde.KWin", "/KWin", "reconfigure"], capture_output=True)
    return variante
