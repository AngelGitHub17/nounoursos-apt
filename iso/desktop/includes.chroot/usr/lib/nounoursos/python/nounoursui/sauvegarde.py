"""Sauvegarde hors de la machine, chiffrée (restic) : disque externe, serveur SFTP ou NounoursOS Server.

La Capsule temporelle garde des copies sur le même disque ; la Sauvegarde les envoie ailleurs, chiffrées
avant de partir (la destination ne voit jamais les fichiers en clair). Pas de Qt ici : utilisé par
Paramètres, par `nounoursos-sauvegarde` et par le minuteur quotidien.

Fichiers (dans ~/.config/nounoursos) :
  sauvegarde.json        destination, dossiers, automatique, dernier résultat
  sauvegarde.cle         mot de passe de chiffrement du dépôt (0600) : à noter, sans lui pas de restauration
  sauvegarde-serveur.cle mot de passe du compte sur NounoursOS Server (0600)
"""
import json
import os
import secrets
import shutil
import subprocess
import time

CONF_DIR = os.path.expanduser("~/.config/nounoursos")
CONF = os.path.join(CONF_DIR, "sauvegarde.json")
CLE = os.path.join(CONF_DIR, "sauvegarde.cle")
CLE_SERVEUR = os.path.join(CONF_DIR, "sauvegarde-serveur.cle")
DOSSIERS_DEFAUT = ["Documents", "Images", "Bureau", "Musique", "Vidéos", "Desktop", "Pictures", "Music", "Videos"]
EXCLUS = [".cache", "node_modules", "__pycache__", ".Trash-*", "*.tmp", ".local/share/Trash"]
GARDER = ["--keep-daily", "7", "--keep-weekly", "4", "--keep-monthly", "12"]
DESTINATIONS = {"dossier": "Disque externe ou dossier", "sftp": "Serveur SFTP / SSH",
                "serveur": "NounoursOS Server"}


class ErreurSauvegarde(Exception):
    pass


def disponible():
    return shutil.which("restic") is not None


def lire():
    conf = {"destination": "", "chemin": "", "utilisateur": "", "dossiers": [], "auto": False,
            "derniere": 0, "resultat": "", "nettoyage": 0}
    try:
        with open(CONF, encoding="utf-8") as f:
            conf.update(json.load(f))
    except (OSError, ValueError):
        pass
    if not conf["dossiers"]:
        conf["dossiers"] = [d for d in DOSSIERS_DEFAUT if os.path.isdir(os.path.expanduser("~/" + d))]
    return conf


def ecrire(conf):
    os.makedirs(CONF_DIR, exist_ok=True)
    tmp = CONF + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(conf, f, ensure_ascii=False, indent=1)
    os.replace(tmp, CONF)


def _ecrire_secret(chemin, valeur):
    os.makedirs(CONF_DIR, exist_ok=True)
    fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        f.write(valeur)
    os.chmod(chemin, 0o600)


def _lire_secret(chemin):
    try:
        with open(chemin) as f:
            return f.read().strip()
    except OSError:
        return ""


def cle():
    """Mot de passe de chiffrement (créé au premier besoin) : à montrer pour qu'il soit noté."""
    c = _lire_secret(CLE)
    if not c:
        # 6 groupes de 5 caractères faciles à recopier (pas de 0/O ni 1/l)
        alphabet = "abcdefghijkmnpqrstuvwxyz23456789"
        c = "-".join("".join(secrets.choice(alphabet) for _ in range(5)) for _ in range(6))
        _ecrire_secret(CLE, c)
    return c


def depot(conf):
    d, ch = conf.get("destination"), (conf.get("chemin") or "").strip()
    if d == "dossier":
        return os.path.join(os.path.expanduser(ch), "NounoursOS-" + os.uname().nodename)
    if d == "sftp":
        # « utilisateur@machine:/chemin » ou « machine:/chemin »
        return "sftp:" + ch.removeprefix("sftp:")
    if d == "serveur":
        hote = ch.removeprefix("http://").removeprefix("https://").removeprefix("rest:").strip("/")
        if ":" not in hote:
            hote += ":8000"
        return f"rest:http://{hote}/{conf.get('utilisateur', '')}/"
    raise ErreurSauvegarde("Aucune destination choisie.")


def environnement(conf):
    env = dict(os.environ, RESTIC_PASSWORD_FILE=CLE, RESTIC_REPOSITORY=depot(conf), LC_ALL="C.UTF-8")
    env.pop("RESTIC_PASSWORD", None)
    if conf.get("destination") == "serveur":
        env["RESTIC_REST_USERNAME"] = conf.get("utilisateur", "")
        env["RESTIC_REST_PASSWORD"] = _lire_secret(CLE_SERVEUR)
    if conf.get("destination") == "sftp":
        # jamais de question interactive dans un minuteur
        env["RESTIC_SFTP_ARGS"] = "-o BatchMode=yes -o ConnectTimeout=15"
    return env


def destination_presente(conf):
    """Un disque externe débranché n'est pas une erreur : on attend le prochain passage."""
    if conf.get("destination") != "dossier":
        return True
    return os.path.isdir(os.path.expanduser(conf.get("chemin") or "/nulle/part"))


def _restic(conf, *args, timeout=None, sortie=None):
    if not disponible():
        raise ErreurSauvegarde("restic n'est pas installé (sudo apt install restic).")
    cle()
    try:
        r = subprocess.run(["restic", *args], env=environnement(conf), stdout=sortie or subprocess.PIPE,
                           stderr=subprocess.PIPE, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise ErreurSauvegarde("La destination ne répond pas.")
    return r


def _message(r):
    texte = (r.stderr or "") + (r.stdout if isinstance(r.stdout, str) else "")
    t = texte.lower()
    if "wrong password" in t or "no key found" in t:
        return "Le mot de passe de chiffrement ne correspond pas à cette sauvegarde."
    if "permission denied" in t and "sftp" in t or "host key verification failed" in t:
        return "Connexion SSH refusée : la clé SSH doit être acceptée par le serveur (ssh-copy-id)."
    if "401" in t or "unauthorized" in t:
        return "Le serveur refuse l'identifiant ou le mot de passe du compte de sauvegarde."
    if "connection refused" in t or "no route to host" in t or "dial tcp" in t or "could not resolve" in t:
        return "La destination est injoignable (réseau, adresse ou serveur éteint)."
    if "no space left" in t:
        return "La destination est pleine."
    lignes = [l for l in texte.strip().splitlines() if l.strip()]
    return lignes[-1][:200] if lignes else f"restic a échoué (code {r.returncode})."


def preparer(conf):
    """Crée le dépôt s'il n'existe pas encore. Renvoie True si un dépôt neuf a été créé."""
    if conf.get("destination") == "dossier":
        os.makedirs(depot(conf), exist_ok=True)
    r = _restic(conf, "cat", "config", timeout=60)
    if r.returncode == 0:
        return False
    if r.returncode != 10 and "does not exist" not in (r.stderr or "") and "unable to open config" not in (r.stderr or ""):
        raise ErreurSauvegarde(_message(r))
    r = _restic(conf, "init", timeout=120)
    if r.returncode != 0:
        raise ErreurSauvegarde(_message(r))
    return True


def sauvegarder(conf=None, journal=None):
    """Envoie les dossiers choisis, puis applique la conservation (7 jours, 4 semaines, 12 mois)."""
    conf = conf or lire()
    maison = os.path.expanduser("~")
    chemins = [os.path.join(maison, d) for d in conf["dossiers"] if os.path.exists(os.path.join(maison, d))]
    if not chemins:
        raise ErreurSauvegarde("Aucun dossier à sauvegarder.")
    try:
        preparer(conf)
        args = ["backup", "--tag", "nounoursos", "--exclude-caches", "--one-file-system"]
        for e in EXCLUS:
            args += ["--exclude", e]
        r = _restic(conf, *args, *chemins, sortie=journal)
        if r.returncode not in (0, 3):     # 3 = quelques fichiers illisibles, sauvegarde quand même faite
            raise ErreurSauvegarde(_message(r))
        nettoyer = time.time() - conf.get("nettoyage", 0) > 7 * 86400
        args = ["forget", "--tag", "nounoursos", "--group-by", "host,tags", *GARDER] + (["--prune"] if nettoyer else [])
        r2 = _restic(conf, *args, timeout=3600)
        if r2.returncode == 0 and nettoyer:
            conf["nettoyage"] = time.time()
        conf.update(derniere=time.time(), resultat="ok" if r.returncode == 0 else
                    "ok (quelques fichiers illisibles ont été ignorés)")
    except ErreurSauvegarde as e:
        conf.update(derniere=time.time(), resultat=str(e))
        ecrire(conf)
        raise
    ecrire(conf)
    return conf["resultat"]


def instantanes(conf=None):
    """Sauvegardes disponibles, de la plus récente à la plus ancienne."""
    conf = conf or lire()
    r = _restic(conf, "snapshots", "--json", "--tag", "nounoursos", timeout=120)
    if r.returncode != 0:
        raise ErreurSauvegarde(_message(r))
    try:
        liste = json.loads(r.stdout or "[]") or []
    except ValueError:
        liste = []
    return sorted(({"id": s["short_id"], "date": s["time"][:16].replace("T", " "), "machine": s.get("hostname", ""),
                    "chemins": s.get("paths", []), "tri": s["time"]} for s in liste), key=lambda s: s["tri"],
                  reverse=True)


def restaurer(ident, cible=None, conf=None):
    """Restaure une sauvegarde dans un dossier neuf (jamais par-dessus les fichiers actuels)."""
    conf = conf or lire()
    if not all(c in "0123456789abcdef" for c in ident) and ident != "latest":
        raise ErreurSauvegarde("Identifiant de sauvegarde invalide.")
    cible = cible or os.path.expanduser("~/Restauration-" + time.strftime("%Y-%m-%d-%H%M"))
    os.makedirs(cible, exist_ok=True)
    # Restaurer à partir du dossier commun (ex. /home/moi) : on obtient cible/Documents, cible/Images…
    source = ident
    chemins = next((s["chemins"] for s in instantanes(conf) if s["id"] == ident or ident == "latest"), [])
    if chemins:
        base = os.path.commonpath([os.path.dirname(c.rstrip("/")) or "/" for c in chemins])
        if base != "/":
            source = f"{ident}:{base}"
    r = _restic(conf, "restore", source, "--target", cible)
    if r.returncode != 0:
        raise ErreurSauvegarde(_message(r))
    return cible


def auto():
    """Appelé chaque jour par nounoursos-sauvegarde.timer."""
    conf = lire()
    if not conf.get("auto") or not conf.get("destination"):
        return "désactivée"
    if not destination_presente(conf):
        return "destination absente (disque débranché ?)"
    if time.time() - conf.get("derniere", 0) < 20 * 3600 and conf.get("resultat", "").startswith("ok"):
        return "déjà faite aujourd'hui"
    return sauvegarder(conf)
