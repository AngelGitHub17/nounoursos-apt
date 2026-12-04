#!/usr/bin/env python3
"""Calamares — NounoursOS : fonctions choisies à l'installation.

L'étape « Fonctions » est le module netinstall, alimenté par /usr/share/nounoursos/fonctions.json :
chaque fonction est un groupe dont le seul « paquet » est un repère « @<clé> ». Ce module, placé
avant « packages », retire ces repères des opérations de paquets (ce ne sont pas de vrais paquets),
puis, sur le système installé :
  - désinstalle les paquets des fonctions décochées ;
  - écrit /etc/nounoursos/fonctions.conf (et les réglages par défaut des comptes) ;
  - désactive ce qui doit l'être (instantanés, mises à jour automatiques).
Sans réponse de l'étape (module absent), tout reste actif.
"""
import json
import os

import libcalamares
from libcalamares.utils import target_env_call, debug

FONCTIONS = "/usr/share/nounoursos/fonctions.json"
MARQUEUR = "@toujours"


def pretty_name():
    return "Réglage des fonctions de NounoursOS"


def _choisies():
    """Ensemble des clés cochées, ou None si l'étape n'a rien transmis."""
    gs = libcalamares.globalstorage
    ops = gs.value("packageOperations") or []
    vus, garder = set(), []
    trouve = False
    for op in ops:
        if not isinstance(op, dict):
            garder.append(op)
            continue
        nouv = {}
        for k, v in op.items():
            if k in ("install", "try_install") and isinstance(v, list):
                reste = []
                for p in v:
                    nom = p.get("package", p.get("name", "")) if isinstance(p, dict) else str(p)
                    if nom.startswith("@"):
                        trouve = True
                        vus.add(nom[1:])
                    else:
                        reste.append(p)
                if reste:
                    nouv[k] = reste
            else:
                nouv[k] = v
        if any(k in nouv for k in ("install", "try_install", "remove", "try_remove", "localInstall")):
            garder.append(nouv)
    gs.insert("packageOperations", garder)
    # Les repères de l'étape « Windows » (@winboat-app:…) ne sont pas des fonctions : sans le
    # repère « @toujours », l'étape Fonctions n'a rien transmis et tout doit rester actif.
    return vus if trouve and "toujours" in vus else None


def _ecrire(racine, chemin, texte):
    p = os.path.join(racine, chemin.lstrip("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(texte)


def _installe(paquet):
    return target_env_call(["sh", "-c", f"dpkg-query -W -f='${{Status}}' {paquet} 2>/dev/null | grep -q 'ok installed'"]) == 0


def run():
    try:
        with open(FONCTIONS, encoding="utf-8") as f:
            fonctions = json.load(f)
    except (OSError, ValueError):
        return None
    choisies = _choisies()
    if choisies is None:
        debug("nounoursos-fonctions : aucune sélection reçue, tout reste actif")
        return None
    eteintes = [f for f in fonctions if f["cle"] not in choisies]
    debug(f"nounoursos-fonctions : décochées = {[f['cle'] for f in eteintes]}")
    racine = libcalamares.globalstorage.value("rootMountPoint")
    if not racine:
        return ("Fonctions de NounoursOS", "Le système installé est introuvable.")

    # 1. Paquets des fonctions décochées
    a_retirer = [p for f in eteintes for p in f.get("paquets", []) if _installe(p)]
    if a_retirer:
        if target_env_call(["env", "DEBIAN_FRONTEND=noninteractive", "apt-get", "purge", "-y", *a_retirer]) != 0:
            debug(f"nounoursos-fonctions : échec du retrait de {a_retirer}")

    # 2. Choix enregistrés (lus par Paramètres › Fonctions et par les services)
    lignes = ["# Fonctions choisies à l'installation (modifiables dans Paramètres › Fonctions)", "[fonctions]"]
    lignes += [f"{f['cle']} = {'true' if f['cle'] in choisies else 'false'}" for f in fonctions]
    _ecrire(racine, "/etc/nounoursos/fonctions.conf", "\n".join(lignes) + "\n")

    cles = {f["cle"] for f in eteintes}
    # 3. Réglages par défaut des comptes (lus avant ceux de l'utilisateur)
    if "veille" in cles:
        _ecrire(racine, "/etc/nounoursos/veille.conf", "[main]\nactive = false\n")
    # 4. Services du système
    if "instantanes" in cles:
        target_env_call(["systemctl", "disable", "nounoursos-instantanes.service"])
    if "maj_auto" in cles:
        _ecrire(racine, "/etc/apt/apt.conf.d/20auto-upgrades",
                'APT::Periodic::Update-Package-Lists "1";\nAPT::Periodic::Unattended-Upgrade "0";\n')
    return None
