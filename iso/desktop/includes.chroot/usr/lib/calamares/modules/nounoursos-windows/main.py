#!/usr/bin/env python3
"""Calamares — NounoursOS : choix de l'étape « Windows ».

L'étape est une instance de netinstall (netinstall@windows) générée au lancement par
nounoursos-installateur-windows, qui a lu les applications du Windows trouvé sur le disque
(/run/nounoursos/windows-detecte.json). Ses cases sont des repères :
  @win-recuperer      récupérer fichiers et réglages au premier démarrage
  @winboat-app:<n>    garder l'application n dans WinBoat (version Windows, réinstallée par winget)
  @linux-app:<n>      installer sa version Linux (ou son équivalent) au premier démarrage
Ce module passe avant nounoursos-fonctions (qui retire ensuite tous les repères « @ ») et écrit :
  - /etc/nounoursos/installation-windows.json : le plan, lu par « Récupérer une installation »
    au premier démarrage ;
  - ~/.config/nounoursos/winboat-applis.json et ~/WinBoat/… dans le dossier du nouveau compte.
S'il faut WinBoat, son repère « @winboat » est ajouté pour qu'il ne soit pas désinstallé.
"""
import json
import os
import sys

import libcalamares
from libcalamares.utils import target_env_call, debug

DETECTE = "/run/nounoursos/windows-detecte.json"


def pretty_name():
    return "Préparation de vos applications Windows"


def _reperes():
    ops = libcalamares.globalstorage.value("packageOperations") or []
    vus = set()
    for op in ops:
        if not isinstance(op, dict):
            continue
        for k in ("install", "try_install"):
            for p in op.get(k) or []:
                nom = p.get("package", p.get("name", "")) if isinstance(p, dict) else str(p)
                if nom.startswith("@"):
                    vus.add(nom[1:])
    return ops, vus


def _ecrire(chemin, texte):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8", newline="") as f:
        f.write(texte)


def run():
    try:
        with open(DETECTE, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return None                                  # pas de Windows trouvé : rien à faire
    ops, vus = _reperes()
    applis = d.get("applis", [])

    def choisis(prefixe):
        res = []
        for v in vus:
            if v.startswith(prefixe):
                try:
                    res.append(applis[int(v[len(prefixe):])])
                except (ValueError, IndexError):
                    pass
        return res
    winboat = [{"nom": a["nom"], "winget": a.get("winget")} for a in choisis("winboat-app:")]
    linux = [a["linux"] for a in choisis("linux-app:") if a.get("linux")]
    recuperer = "win-recuperer" in vus
    debug(f"nounoursos-windows : WinBoat={len(winboat)} Linux={len(linux)} fichiers={recuperer}")

    # WinBoat doit rester installé s'il a des applications à recevoir
    if winboat and "winboat" not in vus:
        ops.append({"install": ["@winboat"], "source": "nounoursos-windows"})
        libcalamares.globalstorage.insert("packageOperations", ops)

    racine = libcalamares.globalstorage.value("rootMountPoint")
    if not racine:
        return ("Applications Windows", "Le système installé est introuvable.")
    plan = {"systeme": d.get("systeme", "Windows"), "partition": d.get("partition", {}),
            "comptes": d.get("comptes", []), "recuperer": recuperer, "linux": linux,
            "winboat": winboat}
    _ecrire(os.path.join(racine, "etc/nounoursos/installation-windows.json"),
            json.dumps(plan, ensure_ascii=False, indent=1))

    # Plan WinBoat directement dans le dossier du nouveau compte
    utilisateur = libcalamares.globalstorage.value("username")
    if winboat and utilisateur:
        sys.path.insert(0, os.environ.get("NOUNOURSOS_PY", "/usr/lib/nounoursos/python"))
        try:
            from nounoursui import winboat_transfert as T
            maison = os.path.join(racine, "home", utilisateur)
            _ecrire(os.path.join(maison, ".config/nounoursos/winboat-applis.json"),
                    json.dumps({"origine": plan["systeme"], "fait": False, "applis": winboat},
                               ensure_ascii=False, indent=1))
            for nom in (T.SCRIPT, T.SCRIPT_COURT):
                _ecrire(os.path.join(maison, "WinBoat", nom), T.script(winboat))
            target_env_call(["chown", "-R", f"{utilisateur}:{utilisateur}",
                             f"/home/{utilisateur}/.config", f"/home/{utilisateur}/WinBoat"])
        except Exception as e:                      # le plan système suffit : l'assistant le reprendra
            debug(f"nounoursos-windows : plan WinBoat non écrit ({e})")
    return None
