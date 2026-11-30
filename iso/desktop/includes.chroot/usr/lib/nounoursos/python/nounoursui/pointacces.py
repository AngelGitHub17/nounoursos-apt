"""Point d'accès Wi-Fi NounoursOS : partager la connexion de l'ordinateur (NetworkManager).

Réglages (nom et mot de passe) dans ~/.config/nounoursos/pointacces.conf. N'importe pas Qt.
"""
import configparser
import getpass
import os
import secrets
import subprocess

CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos",
                      "pointacces.conf")
CONNEXION = "Point d'accès NounoursOS"


class ErreurPointAcces(Exception):
    pass


def _nmcli(*args, timeout=30):
    return subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=timeout)


def reglages():
    c = configparser.ConfigParser()
    c.read(CONFIG)
    if not c.has_section("main"):
        alphabet = "abcdefghjkmnpqrstuvwxyz23456789"
        c["main"] = {"nom": f"NounoursOS de {getpass.getuser()}",
                     "motdepasse": "".join(secrets.choice(alphabet) for _ in range(10))}
        os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
        fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            c.write(f)
    return c["main"]["nom"], c["main"]["motdepasse"]


def enregistrer(nom, mdp):
    if not nom.strip() or len(nom.encode()) > 32:
        raise ErreurPointAcces("Le nom du réseau doit faire entre 1 et 32 caractères.")
    if not 8 <= len(mdp) <= 63:
        raise ErreurPointAcces("Le mot de passe doit faire entre 8 et 63 caractères.")
    c = configparser.ConfigParser()
    c["main"] = {"nom": nom.strip(), "motdepasse": mdp}
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    fd = os.open(CONFIG, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        c.write(f)


def interface_wifi():
    for l in _nmcli("-t", "-f", "DEVICE,TYPE", "device").stdout.splitlines():
        dev, _, typ = l.partition(":")
        if typ == "wifi":
            return dev
    return None


def actif():
    return any(l.split(":")[0] == CONNEXION for l in
               _nmcli("-t", "-f", "NAME", "connection", "show", "--active").stdout.splitlines())


def demarrer():
    dev = interface_wifi()
    if not dev:
        raise ErreurPointAcces("Aucune carte Wi-Fi trouvée.")
    nom, mdp = reglages()
    r = _nmcli("device", "wifi", "hotspot", "ifname", dev, "con-name", CONNEXION, "ssid", nom, "password", mdp,
               timeout=60)
    if r.returncode != 0:
        err = r.stderr.strip()
        if "not supported" in err.lower() or "ap mode" in err.lower():
            raise ErreurPointAcces("Cette carte Wi-Fi ne sait pas créer de point d'accès.")
        raise ErreurPointAcces("Démarrage impossible : " + (err.splitlines() or ["erreur inconnue"])[-1])


def arreter():
    _nmcli("connection", "down", "id", CONNEXION)


def code_qr():
    """Texte du QR code Wi-Fi (reconnu par l'appareil photo des iPhone et Android)."""
    nom, mdp = reglages()
    speciaux = set('\\;,:"')
    e = lambda s: "".join("\\" + ch if ch in speciaux else ch for ch in s)
    return f"WIFI:T:WPA;S:{e(nom)};P:{e(mdp)};;"
