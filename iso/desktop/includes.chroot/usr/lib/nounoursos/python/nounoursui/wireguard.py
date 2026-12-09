"""VPN WireGuard NounoursOS : importer un fichier .conf dans NetworkManager, allumer, éteindre, connexion
automatique (pour garder l'ordinateur joignable à distance). N'importe pas Qt.

NetworkManager gère WireGuard lui-même (module du noyau) : pas besoin de wg-quick ni de droits root,
un compte du groupe netdev peut créer la connexion. Les clés restent dans NetworkManager (fichier root 600).
"""
import json
import os
import re
import subprocess
import tempfile


class ErreurWireGuard(Exception):
    pass


def _nmcli(*args, timeout=30):
    try:
        return subprocess.run(["nmcli", *args], capture_output=True, text=True, timeout=timeout,
                              env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired) as e:
        raise ErreurWireGuard(f"NetworkManager ne répond pas ({e}).")


def _champs(ligne):
    """Découpe une ligne de « nmcli -t » (les « : » des valeurs sont échappés en « \\: »)."""
    return [c.replace("\\:", ":") for c in re.split(r"(?<!\\):", ligne)]


def tunnels():
    """[{nom, uuid, actif, auto, adresse, serveur}] des connexions WireGuard."""
    r = _nmcli("-t", "-f", "NAME,UUID,TYPE,ACTIVE,AUTOCONNECT", "connection", "show")
    res = []
    for l in r.stdout.splitlines():
        c = _champs(l)
        if len(c) >= 5 and c[2] == "wireguard":
            res.append({"nom": c[0], "uuid": c[1], "actif": c[3] == "yes", "auto": c[4] == "yes"})
    for t in res:
        d = _nmcli("-t", "-f", "ipv4.addresses,IP4.ADDRESS", "connection", "show", t["uuid"]).stdout
        adresses = [_champs(l)[1] for l in d.splitlines() if len(_champs(l)) > 1 and _champs(l)[1]]
        t["adresse"] = adresses[0].split("/")[0] if adresses else ""
        t["serveur"] = _serveurs().get(t["nom"], "")
    return res


SERVEURS = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos",
                        "wireguard.json")


def _serveurs():
    """{interface: serveur} retenus à l'import (nmcli ne montre pas les pairs, « wg show » demande root)."""
    try:
        with open(SERVEURS, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def _retenir_serveur(iface, serveur):
    d = _serveurs()
    if serveur:
        d[iface] = serveur
    else:
        d.pop(iface, None)
    os.makedirs(os.path.dirname(SERVEURS), exist_ok=True)
    with open(SERVEURS, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=1)


def nom_interface(nom):
    """Nom d'interface valide (15 caractères, lettres/chiffres/_-) tiré du nom du fichier."""
    base = re.sub(r"[^A-Za-z0-9_-]", "", os.path.splitext(os.path.basename(nom))[0])[:15]
    return base or "wg0"


def verifier(texte):
    """Vérifie qu'un fichier ressemble à une configuration WireGuard ; renvoie un message d'erreur ou None."""
    if "[Interface]" not in texte or "[Peer]" not in texte:
        return "Ce fichier n'est pas une configuration WireGuard (sections [Interface] et [Peer] attendues)."
    if not re.search(r"(?mi)^\s*PrivateKey\s*=\s*\S+", texte):
        return "La clé privée (PrivateKey) manque dans le fichier."
    if not re.search(r"(?mi)^\s*Endpoint\s*=\s*\S+", texte):
        return ("Aucun serveur (Endpoint) dans le fichier : cet ordinateur ne saurait pas à qui se connecter.")
    return None


def importer(chemin, auto=True):
    """Importe un .conf (comme ceux d'une Freebox, d'un serveur ou de l'appli WireGuard). Renvoie le nom."""
    try:
        with open(chemin, encoding="utf-8-sig") as f:
            texte = f.read()
    except (OSError, UnicodeDecodeError) as e:
        raise ErreurWireGuard(f"Fichier illisible ({e}).")
    erreur = verifier(texte)
    if erreur:
        raise ErreurWireGuard(erreur)
    iface = nom_interface(chemin)
    existants = {t["nom"] for t in tunnels()}
    n, base = 2, iface
    while iface in existants:
        iface = f"{base[:13]}{n}"
        n += 1
    # nmcli nomme l'interface d'après le fichier : copie temporaire au bon nom
    with tempfile.TemporaryDirectory() as d:
        copie = os.path.join(d, iface + ".conf")
        fd = os.open(copie, os.O_WRONLY | os.O_CREAT, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(texte)
        r = _nmcli("connection", "import", "type", "wireguard", "file", copie)
    if r.returncode != 0:
        raise ErreurWireGuard("Import refusé par NetworkManager : " + (r.stderr.strip() or r.stdout.strip()))
    m = re.search(r"(?mi)^\s*Endpoint\s*=\s*(\S+)", texte)
    _retenir_serveur(iface, m.group(1) if m else "")
    regler_auto(iface, auto)
    return iface


def _uuid(nom):
    for t in tunnels():
        if nom in (t["nom"], t["uuid"]):
            return t["uuid"]
    raise ErreurWireGuard(f"Tunnel inconnu : {nom}")


def allumer(nom):
    r = _nmcli("connection", "up", _uuid(nom), timeout=60)
    if r.returncode != 0:
        raise ErreurWireGuard("Connexion impossible : " + (r.stderr.strip() or r.stdout.strip()))


def eteindre(nom):
    r = _nmcli("connection", "down", _uuid(nom))
    if r.returncode != 0:
        raise ErreurWireGuard(r.stderr.strip() or r.stdout.strip())


def regler_auto(nom, auto):
    """Connexion automatique : le tunnel revient seul au démarrage et après une coupure de réseau,
    même avant l'ouverture de session (connexion système), pour rester joignable à distance."""
    r = _nmcli("connection", "modify", _uuid(nom), "connection.autoconnect", "yes" if auto else "no",
               "connection.autoconnect-retries", "0", "connection.permissions", "")
    if r.returncode != 0:
        raise ErreurWireGuard(r.stderr.strip() or r.stdout.strip())


def supprimer(nom):
    uuid = _uuid(nom)
    noms = [t["nom"] for t in tunnels() if t["uuid"] == uuid]
    r = _nmcli("connection", "delete", uuid)
    if r.returncode != 0:
        raise ErreurWireGuard(r.stderr.strip() or r.stdout.strip())
    for n in noms:
        _retenir_serveur(n, "")


def main(argv=None):
    """nounoursos-wireguard [liste|importer <fichier.conf>|allumer|eteindre|auto on|off|supprimer <nom>]"""
    import sys
    a = sys.argv[1:] if argv is None else argv
    try:
        if not a or a[0] == "liste":
            for t in tunnels():
                print(f"{t['nom']}  {'allumé' if t['actif'] else 'éteint'}  auto={'oui' if t['auto'] else 'non'}  "
                      f"{t['adresse']}  {t['serveur']}")
        elif a[0] == "importer" and len(a) == 2:
            print(importer(a[1]))
        elif a[0] == "allumer" and len(a) == 2:
            allumer(a[1])
        elif a[0] == "eteindre" and len(a) == 2:
            eteindre(a[1])
        elif a[0] == "auto" and len(a) == 3 and a[2] in ("on", "off"):
            regler_auto(a[1], a[2] == "on")
        elif a[0] == "supprimer" and len(a) == 2:
            supprimer(a[1])
        else:
            print(main.__doc__)
            return 2
    except ErreurWireGuard as e:
        print(e, file=sys.stderr)
        return 1
    return 0
