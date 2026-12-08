"""Bloqueur de publicités : publicités, traqueurs et sites malveillants bloqués pour tout le système.

Liste « StevenBlack/hosts » (publicités + logiciels malveillants), écrite entre deux repères dans
/etc/hosts : chaque application en profite (navigateurs, jeux, applications). Mise à jour chaque
semaine. Les sites autorisés (/etc/nounoursos/bloqueur-autorises.conf) ne sont jamais bloqués.
Exécuté en root (helper « bloqueur activer|desactiver|maj|autoriser|interdire »).
"""
import os
import re
import urllib.request

LISTE = os.environ.get("NOUNOURSOS_BLOQUEUR_URL",
                       "https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts")
HOSTS = os.environ.get("NOUNOURSOS_HOSTS", "/etc/hosts")
AUTORISES = os.environ.get("NOUNOURSOS_BLOQUEUR_AUTORISES", "/etc/nounoursos/bloqueur-autorises.conf")
DEBUT = "# --- NounoursOS : bloqueur de publicités (début, ne pas modifier) ---"
FIN = "# --- NounoursOS : bloqueur de publicités (fin) ---"
DOMAINE = re.compile(r"^(?=.{1,253}$)([a-z0-9_](?:[a-z0-9_-]{0,61}[a-z0-9_])?\.)+[a-z][a-z0-9-]{1,62}$")
PROTEGES = {"localhost", "localhost.localdomain", "local", "broadcasthost", "ip6-localhost", "ip6-loopback",
            "0.0.0.0", "nounourscorp.fr", "github.com", "raw.githubusercontent.com", "deb.debian.org",
            "security.debian.org", "angelgithub17.github.io"}


def autorises():
    try:
        return {l.strip().lower() for l in open(AUTORISES, encoding="utf-8") if l.strip() and not l.startswith("#")}
    except OSError:
        return set()


def telecharger():
    req = urllib.request.Request(LISTE, headers={"User-Agent": "NounoursOS-bloqueur"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read(40 * 1024 ** 2).decode("utf-8", "replace")


def domaines(texte):
    ok = autorises() | PROTEGES
    res = set()
    for l in texte.splitlines():
        l = l.split("#", 1)[0].strip()
        p = l.split()
        if len(p) >= 2 and p[0] in ("0.0.0.0", "127.0.0.1"):
            for d in p[1:]:
                d = d.lower().rstrip(".")
                if DOMAINE.match(d) and d not in ok and not any(d.endswith("." + a) for a in ok):
                    res.add(d)
    return sorted(res)


def _sans_bloc(texte):
    return re.sub(re.escape(DEBUT) + r".*?" + re.escape(FIN) + r"\n?", "", texte, flags=re.S)


def ecrire(liste):
    try:
        actuel = open(HOSTS, encoding="utf-8").read()
    except OSError:
        actuel = "127.0.0.1\tlocalhost\n"
    base = _sans_bloc(actuel).rstrip("\n") + "\n"
    bloc = "" if not liste else DEBUT + "\n" + "".join(f"0.0.0.0 {d}\n" for d in liste) + FIN + "\n"
    tmp = HOSTS + ".nounoursos"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(base + ("\n" + bloc if bloc else ""))
    os.chmod(tmp, 0o644)
    os.replace(tmp, HOSTS)


def actif():
    try:
        return DEBUT in open(HOSTS, encoding="utf-8").read()
    except OSError:
        return False


def nombre():
    try:
        t = open(HOSTS, encoding="utf-8").read()
    except OSError:
        return 0
    m = re.search(re.escape(DEBUT) + r"(.*?)" + re.escape(FIN), t, re.S)
    return sum(1 for l in m.group(1).splitlines() if l.startswith("0.0.0.0 ")) if m else 0


def main(argv):
    if not argv:
        print("usage : activer | desactiver | maj | autoriser <domaine> | interdire <domaine> | etat")
        return 2
    action = argv[0]
    if action == "etat":
        print(f"{'actif' if actif() else 'inactif'} {nombre()}")
        return 0
    if action == "desactiver":
        ecrire([])
        return 0
    if action in ("autoriser", "interdire") and len(argv) == 2:
        d = argv[1].lower().strip().removeprefix("https://").removeprefix("http://").split("/")[0]
        if not DOMAINE.match(d):
            print("Nom de site invalide.")
            return 1
        a = autorises()
        a = (a | {d}) if action == "autoriser" else (a - {d})
        os.makedirs(os.path.dirname(AUTORISES), exist_ok=True)
        with open(AUTORISES, "w", encoding="utf-8") as f:
            f.write("# Sites jamais bloqués par le bloqueur de publicités (un par ligne)\n" + "".join(
                x + "\n" for x in sorted(a)))
        if not actif():
            return 0
        action = "maj"
    if action in ("activer", "maj"):
        if action == "maj" and not actif():
            return 0                          # minuteur hebdomadaire : rien à faire s'il est éteint
        try:
            liste = domaines(telecharger())
        except Exception as e:
            print(f"Téléchargement impossible : {e}")
            return 1
        if len(liste) < 1000 and not os.environ.get("NOUNOURSOS_BLOQUEUR_URL"):
            print("Liste reçue trop courte : rien n'est changé.")
            return 1
        ecrire(liste)
        print(f"actif {len(liste)}")
        return 0
    return 2
