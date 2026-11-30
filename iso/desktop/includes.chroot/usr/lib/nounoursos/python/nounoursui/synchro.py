"""Préférences NounoursOS synchronisées avec NounoursAccount (?r=prefs/get|put).

Ce qui voyage (jamais de secret) : thème, mode clair/sombre, teinte, disposition, fond d'écran
NounoursOS, écran de veille, modes Concentration, automatisations, réglages de l'assistant.
Fusion fichier par fichier : ce qui n'a pas changé ici depuis la dernière synchro prend la version
du compte, ce qui a changé ici l'emporte et repart vers le compte. N'importe pas Qt.
"""
import hashlib
import json
import os
import socket
import subprocess
import time

from . import compte as C

APP = "nounoursos"
DOSSIER = C.CONFIG_DIR
ETAT = os.path.join(C.CACHE_DIR, "synchro.json")
REGLAGE = os.path.join(DOSSIER, "synchro.json")
# Fichiers de ~/.config/nounoursos synchronisés (texte, petits, sans secret)
FICHIERS = ["apparence.conf", "disposition", "veille.conf", "concentration.json", "automatisations.json",
            "assistant.json"]
FONDS_OK = ("/usr/share/wallpapers/", "/usr/share/nounoursos/")


def active():
    try:
        with open(REGLAGE) as f:
            return bool(json.load(f).get("active"))
    except (OSError, ValueError):
        return False


def activer(oui):
    os.makedirs(DOSSIER, exist_ok=True)
    with open(REGLAGE, "w") as f:
        json.dump({"active": bool(oui)}, f)


def _etat():
    try:
        with open(ETAT) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {"version": 0, "empreintes": {}, "derniere": 0}


def _ecrire_etat(e):
    os.makedirs(os.path.dirname(ETAT), exist_ok=True)
    with open(ETAT, "w") as f:
        json.dump(e, f)


def _empreinte(v):
    return hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()[:16]


def fond_actuel():
    try:
        r = subprocess.run(["kreadconfig6", "--file", "plasma-org.kde.plasma.desktop-appletsrc", "--group",
                            "Containments", "--group", "1", "--group", "Wallpaper", "--group", "org.kde.image",
                            "--group", "General", "--key", "Image"], capture_output=True, text=True, timeout=5)
        f = r.stdout.strip().removeprefix("file://")
    except (OSError, subprocess.TimeoutExpired):
        return None
    return f if f.startswith(FONDS_OK) else None


def instantane():
    """{clé: contenu} de ce qui se synchronise sur cette machine."""
    res = {}
    for nom in FICHIERS:
        try:
            with open(os.path.join(DOSSIER, nom), encoding="utf-8") as f:
                contenu = f.read()
        except OSError:
            continue
        if len(contenu) < 16384:
            res[nom] = contenu
    fond = fond_actuel()
    if fond:
        res["fond"] = fond
    return res


def appliquer(changes):
    """Écrit les fichiers reçus, puis applique ce qui se voit tout de suite (thème, disposition, fond)."""
    for nom, contenu in changes.items():
        if nom in FICHIERS:
            os.makedirs(DOSSIER, exist_ok=True)
            tmp = os.path.join(DOSSIER, nom + ".synchro")
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(contenu)
            os.replace(tmp, os.path.join(DOSSIER, nom))
    if "apparence.conf" in changes:
        try:
            from . import themes as TH
            t, mode = TH.actuel()
            TH.appliquer(t["id"], mode, fond="fond" not in changes)
        except Exception:
            pass
    if "disposition" in changes:
        d = changes["disposition"].strip()
        if d in ("classique", "mac"):
            subprocess.run(["nounoursos-disposition", d], capture_output=True, timeout=60)
    if "fond" in changes and str(changes["fond"]).startswith(FONDS_OK) and os.path.exists(changes["fond"]):
        subprocess.run(["plasma-apply-wallpaperimage", changes["fond"]], capture_output=True, timeout=30)


def synchroniser(jeton=None, essais=2):
    """Une passe complète. Renvoie un court message pour l'interface."""
    jeton = jeton or (C.lire() or {}).get("token")
    if not jeton:
        raise C.ErreurCompte("Connectez-vous à NounoursAccount pour synchroniser.")
    etat = _etat()
    distant = C._appel(f"prefs/get&app={APP}", jeton=jeton)
    donnees = distant.get("data") or {}
    local = instantane()
    anciennes = etat.get("empreintes", {})
    recu = {}
    premiere = etat.get("version", 0) == 0
    if distant.get("version", 0) > etat.get("version", 0):
        # Le compte a changé ailleurs : on prend ce qui n'a pas été modifié ici depuis la dernière fois.
        # Première synchro de cet appareil : le compte l'emporte (on retrouve ses réglages habituels).
        for cle, valeur in donnees.items():
            if cle not in FICHIERS + ["fond"]:
                continue
            modifie_ici = not premiere and cle in local and _empreinte(local[cle]) != anciennes.get(cle)
            if not modifie_ici and local.get(cle) != valeur:
                recu[cle] = valeur
        if recu:
            appliquer(recu)
            local = instantane()
            local.update({k: v for k, v in recu.items() if k not in local})
    fusion = dict(donnees)
    fusion.update(local)
    envoye = False
    if fusion != donnees:
        try:
            r = C._appel("prefs/put", {"app": APP, "data": fusion, "base_version": distant.get("version", 0),
                                       "by": socket.gethostname()[:80]}, jeton=jeton)
            version = r.get("version", 0)
            envoye = True
        except C.ErreurCompte as e:
            if "autre appareil" in str(e) and essais > 1:
                return synchroniser(jeton, essais - 1)
            raise
    else:
        version = distant.get("version", 0)
    _ecrire_etat({"version": version, "empreintes": {k: _empreinte(v) for k, v in fusion.items()},
                  "derniere": time.time()})
    if recu and envoye:
        return "Préférences fusionnées avec celles de vos autres appareils."
    if recu:
        return "Préférences récupérées depuis votre compte (" + (distant.get("by") or "autre appareil") + ")."
    if envoye:
        return "Préférences envoyées sur votre compte."
    return "Tout est à jour."


def derniere():
    return _etat().get("derniere", 0)
