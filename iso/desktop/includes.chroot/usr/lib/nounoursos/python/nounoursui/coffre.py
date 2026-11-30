"""Coffre-fort NounoursOS : un dossier chiffré (gocryptfs).

Les fichiers chiffrés sont dans ~/.local/share/nounoursos/coffre ; une fois ouvert, le coffre
apparaît dans ~/Coffre-fort. Il se referme tout seul après un temps sans utilisation.
Le mot de passe n'est jamais enregistré. N'importe pas Qt.
"""
import os
import re
import shutil
import subprocess

DONNEES = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "nounoursos")
CHIFFRE = os.path.join(DONNEES, "coffre")
POINT = os.path.expanduser("~/Coffre-fort")


class ErreurCoffre(Exception):
    pass


def disponible():
    return bool(shutil.which("gocryptfs"))


def existe():
    return os.path.exists(os.path.join(CHIFFRE, "gocryptfs.conf"))


def ouvert():
    return os.path.ismount(POINT)


def creer(mdp):
    """Crée le coffre ; renvoie la clé de secours (à noter : seul moyen d'ouvrir sans le mot de passe)."""
    if len(mdp) < 8:
        raise ErreurCoffre("Choisissez un mot de passe d'au moins 8 caractères.")
    if existe():
        raise ErreurCoffre("Le coffre existe déjà.")
    os.makedirs(CHIFFRE, mode=0o700, exist_ok=True)
    r = subprocess.run(["gocryptfs", "-init", CHIFFRE], input=mdp + "\n", capture_output=True, text=True,
                       timeout=120)
    if r.returncode != 0:
        raise ErreurCoffre("Création impossible : " + (r.stderr.strip().splitlines() or ["erreur inconnue"])[-1])
    # Clé de secours (gocryptfs ne l'affiche pas hors d'un terminal) : à noter sur papier
    x = subprocess.run(["gocryptfs-xray", "-dumpmasterkey", os.path.join(CHIFFRE, "gocryptfs.conf")],
                       input=mdp + "\n", capture_output=True, text=True, timeout=60)
    cle = re.search(r"\b([0-9a-f]{64})\b", x.stdout)
    if not cle:
        return None
    k = cle.group(1)
    return "-".join(k[i:i + 8] for i in range(0, 64, 8))


def ouvrir(mdp, minutes=15):
    if ouvert():
        return
    os.makedirs(POINT, mode=0o700, exist_ok=True)
    args = ["gocryptfs", "-q"]
    if minutes:
        args += ["-idle", f"{int(minutes)}m"]
    r = subprocess.run(args + [CHIFFRE, POINT], input=mdp + "\n", capture_output=True, text=True, timeout=120)
    if r.returncode == 12:
        raise ErreurCoffre("Mot de passe incorrect.")
    if r.returncode != 0:
        raise ErreurCoffre("Ouverture impossible : " + (r.stderr.strip().splitlines() or ["erreur inconnue"])[-1])


def fermer():
    if not ouvert():
        return
    for outil in ("fusermount3", "fusermount"):
        if shutil.which(outil):
            r = subprocess.run([outil, "-u", POINT], capture_output=True, text=True, timeout=30)
            if r.returncode == 0:
                return
            if "busy" in r.stderr.lower():
                raise ErreurCoffre("Un fichier du coffre est encore ouvert : fermez-le puis réessayez.")
    raise ErreurCoffre("Fermeture impossible.")


def changer_mdp(ancien, nouveau):
    if len(nouveau) < 8:
        raise ErreurCoffre("Choisissez un mot de passe d'au moins 8 caractères.")
    r = subprocess.run(["gocryptfs", "-passwd", CHIFFRE], input=f"{ancien}\n{nouveau}\n", capture_output=True,
                       text=True, timeout=120)
    if r.returncode == 12:
        raise ErreurCoffre("Ancien mot de passe incorrect.")
    if r.returncode != 0:
        raise ErreurCoffre("Changement impossible.")
