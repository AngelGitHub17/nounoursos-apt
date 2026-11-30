"""Bureau à distance NounoursOS : partager son écran (KRdp) ou prendre la main sur un autre PC (KRDC).

Le partage se fait avec un code à 6 chiffres, nouveau à chaque fois, jamais enregistré sur disque.
La personne devant l'écran partagé doit aussi accepter (fenêtre de KDE). N'importe pas Qt.
"""
import os
import secrets
import shutil
import signal
import subprocess

ETAT = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "nounoursos-partage.pid")
UTILISATEUR = "nounours"
PORT = 3389


def disponible():
    return bool(shutil.which("krdpserver"))


def client_disponible():
    return bool(shutil.which("krdc"))


def actif():
    try:
        pid = int(open(ETAT).read().strip())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def partager():
    """Démarre le partage ; renvoie le code à 6 chiffres."""
    arreter()
    code = f"{secrets.randbelow(10 ** 6):06d}"
    p = subprocess.Popen(["krdpserver", "-u", UTILISATEUR, "-p", code, "--port", str(PORT)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    with open(ETAT, "w") as f:
        f.write(str(p.pid))
    return code


def arreter():
    pid = actif()
    if pid:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    try:
        os.unlink(ETAT)
    except OSError:
        pass


def adresses():
    try:
        return [a for a in subprocess.run(["hostname", "-I"], capture_output=True, text=True,
                                          timeout=5).stdout.split() if ":" not in a]
    except (OSError, subprocess.TimeoutExpired):
        return []


def prendre_la_main(adresse):
    adresse = adresse.strip()
    if not adresse:
        return False
    subprocess.Popen(["krdc", f"rdp://{UTILISATEUR}@{adresse}:{PORT}"], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True
