"""Automatisations NounoursOS : « quand … alors … ».

Règles dans ~/.config/nounoursos/automatisations.json, appliquées par le service
nounoursos-automatisations (ouverture de session, un passage toutes les 20 s).
Le même service gère le thème clair/sombre automatique (lever et coucher du soleil).
N'importe pas Qt (utilisable par le service).
"""
import datetime
import glob
import json
import math
import os
import subprocess
import uuid

CONFIG_DIR = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos")
FICHIER = os.path.join(CONFIG_DIR, "automatisations.json")
JOURS = ["lun", "mar", "mer", "jeu", "ven", "sam", "dim"]

# Déclencheurs : type → (libellé, paramètres par défaut)
QUAND = {
    "heure": ("À une heure précise", {"heure": "18:30", "jours": [0, 1, 2, 3, 4]}),
    "connexion": ("À l'ouverture de session", {}),
    "secteur": ("Quand l'ordinateur est branché", {}),
    "batterie": ("Quand il passe sur batterie", {}),
    "batterie_faible": ("Quand la batterie descend sous…", {"seuil": 20}),
    "wifi": ("Quand je me connecte au Wi-Fi…", {"ssid": ""}),
    "appli": ("Quand j'ouvre l'appli…", {"processus": "steam"}),
    "appli_fermee": ("Quand je ferme l'appli…", {"processus": "steam"}),
}
# Actions : type → (libellé, paramètres par défaut)
ALORS = {
    "mode": ("Mode Concentration", {"mode": "travail"}),
    "theme": ("Mode clair ou sombre", {"mode": "sombre"}),
    "volume": ("Régler le volume", {"niveau": 30}),
    "luminosite": ("Régler la luminosité", {"niveau": 50}),
    "ndp": ("Ne pas déranger", {"actif": True}),
    "energie": ("Profil d'énergie", {"profil": "power-saver"}),
    "wifi": ("Wi-Fi", {"actif": True}),
    "lancer": ("Ouvrir une appli", {"appli": "org.kde.dolphin.desktop"}),
    "notification": ("M'envoyer un rappel", {"texte": "C'est l'heure !"}),
}
MODES = {"travail": "Travail", "jeu": "Jeu", "stream": "Stream", "aucun": "Aucun (désactiver)"}
PROFILS = {"power-saver": "Économie d'énergie", "balanced": "Équilibré", "performance": "Performances"}

MODELES = [
    {"nom": "Le soir en semaine : mode Stream",
     "quand": {"type": "heure", "heure": "18:30", "jours": [0, 1, 2, 3]},
     "alors": [{"type": "mode", "mode": "stream"}]},
    {"nom": "Sur batterie : économie d'énergie",
     "quand": {"type": "batterie"}, "alors": [{"type": "energie", "profil": "power-saver"},
                                              {"type": "luminosite", "niveau": 60}]},
    {"nom": "Branché : mode équilibré", "quand": {"type": "secteur"},
     "alors": [{"type": "energie", "profil": "balanced"}]},
    {"nom": "Steam ouvert : mode Jeu", "quand": {"type": "appli", "processus": "steam"},
     "alors": [{"type": "mode", "mode": "jeu"}]},
    {"nom": "Steam fermé : fin du mode Jeu", "quand": {"type": "appli_fermee", "processus": "steam"},
     "alors": [{"type": "mode", "mode": "aucun"}]},
    {"nom": "Batterie faible : on économise", "quand": {"type": "batterie_faible", "seuil": 15},
     "alors": [{"type": "luminosite", "niveau": 30}, {"type": "notification", "texte": "Batterie faible : branchez l'ordinateur."}]},
]


# --- Fichier ----------------------------------------------------------------------------
def lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, list) else []
    except (OSError, ValueError):
        return []


def ecrire(regles):
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(FICHIER + ".tmp", "w", encoding="utf-8") as f:
        json.dump(regles, f, indent=2, ensure_ascii=False)
    os.replace(FICHIER + ".tmp", FICHIER)


def ajouter(nom, quand, alors):
    r = lire()
    r.append({"id": uuid.uuid4().hex[:10], "nom": nom, "actif": True, "quand": quand, "alors": alors})
    ecrire(r)
    return r[-1]


def resume(regle):
    """Phrase lisible : « En semaine à 18:30 → mode Stream »."""
    q = regle["quand"]
    t = q["type"]
    if t == "heure":
        j = q.get("jours", [])
        jours = ("Tous les jours" if len(j) == 7 else "En semaine" if j == [0, 1, 2, 3, 4] else
                 "Le week-end" if j == [5, 6] else ", ".join(JOURS[i] for i in j) or "Jamais")
        debut = f"{jours} à {q.get('heure')}"
    elif t == "batterie_faible":
        debut = f"Batterie sous {q.get('seuil')} %"
    elif t == "wifi":
        debut = f"Connecté à « {q.get('ssid')} »"
    elif t in ("appli", "appli_fermee"):
        debut = f"{'Ouverture' if t == 'appli' else 'Fermeture'} de {q.get('processus')}"
    else:
        debut = QUAND[t][0]
    fins = []
    for a in regle["alors"]:
        k = a["type"]
        if k == "mode":
            fins.append("fin du mode Concentration" if a["mode"] == "aucun" else f"mode {MODES.get(a['mode'])}")
        elif k == "theme":
            fins.append(f"thème {a['mode']}")
        elif k in ("volume", "luminosite"):
            fins.append(f"{'volume' if k == 'volume' else 'luminosité'} {a['niveau']} %")
        elif k in ("ndp", "wifi"):
            fins.append(f"{'Ne pas déranger' if k == 'ndp' else 'Wi-Fi'} {'activé' if a['actif'] else 'coupé'}")
        elif k == "energie":
            fins.append(PROFILS.get(a["profil"], a["profil"]).lower())
        elif k == "lancer":
            fins.append("ouvrir " + a["appli"].replace(".desktop", "").split(".")[-1])
        elif k == "notification":
            fins.append("rappel")
    return f"{debut} → {', '.join(fins) or 'rien'}"


# --- Capteurs ------------------------------------------------------------------------------
def _sortie(cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=8).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def sur_secteur():
    for d in glob.glob("/sys/class/power_supply/*"):
        try:
            if open(f"{d}/type").read().strip() == "Mains":
                return open(f"{d}/online").read().strip() == "1"
        except OSError:
            pass
    return None                   # ordinateur de bureau : pas de batterie


def batterie():
    for d in glob.glob("/sys/class/power_supply/BAT*"):
        try:
            return int(open(f"{d}/capacity").read().strip())
        except (OSError, ValueError):
            pass
    return None


def ssid():
    for l in _sortie(["nmcli", "-t", "-f", "ACTIVE,SSID", "dev", "wifi"]).splitlines():
        if l.startswith("yes:"):
            return l[4:].replace("\\:", ":")
    return None


def processus(nom):
    return subprocess.run(["pgrep", "-x", "-i", nom], capture_output=True).returncode == 0 or \
        subprocess.run(["pgrep", "-f", "-i", f"/{nom}( |$)"], capture_output=True).returncode == 0


def etat():
    return {"secteur": sur_secteur(), "batterie": batterie(), "ssid": ssid()}


# --- Soleil (thème automatique) ---------------------------------------------------------------
def coordonnees():
    """Latitude/longitude du fuseau horaire (zone1970.tab), Paris par défaut."""
    tz = _sortie(["timedatectl", "show", "-p", "Timezone", "--value"]).strip()
    if not tz:
        try:
            tz = os.path.realpath("/etc/localtime").split("zoneinfo/")[1]
        except (IndexError, OSError):
            tz = ""
    try:
        for l in open("/usr/share/zoneinfo/zone1970.tab", encoding="utf-8"):
            p = l.split("\t")
            if len(p) > 2 and p[2].strip() == tz:
                c = p[1]
                i = max(c.rfind("+"), c.rfind("-"))
                lat, lon = c[:i], c[i:]

                def dms(s, deg):
                    signe = -1 if s[0] == "-" else 1
                    s = s[1:]
                    d, m, sec = int(s[:deg]), int(s[deg:deg + 2]), int(s[deg + 2:deg + 4] or 0)
                    return signe * (d + m / 60 + sec / 3600)
                return dms(lat, 2), dms(lon, 3)
    except OSError:
        pass
    return 48.8667, 2.3333


def soleil(jour=None, lat=None, lon=None):
    """(lever, coucher) en datetime locaux (algorithme de la NOAA, précis à quelques minutes)."""
    jour = jour or datetime.date.today()
    if lat is None:
        lat, lon = coordonnees()
    n = jour.timetuple().tm_yday
    g = 2 * math.pi / 365 * (n - 1)
    eqt = 229.18 * (0.000075 + 0.001868 * math.cos(g) - 0.032077 * math.sin(g) - 0.014615 * math.cos(2 * g)
                    - 0.040849 * math.sin(2 * g))
    decl = (0.006918 - 0.399912 * math.cos(g) + 0.070257 * math.sin(g) - 0.006758 * math.cos(2 * g)
            + 0.000907 * math.sin(2 * g) - 0.002697 * math.cos(3 * g) + 0.00148 * math.sin(3 * g))
    la = math.radians(lat)
    x = math.cos(math.radians(90.833)) / (math.cos(la) * math.cos(decl)) - math.tan(la) * math.tan(decl)
    x = max(-1.0, min(1.0, x))
    ha = math.degrees(math.acos(x))
    midi = datetime.datetime.combine(jour, datetime.time(0), tzinfo=datetime.timezone.utc)
    lever = midi + datetime.timedelta(minutes=720 - 4 * (lon + ha) - eqt)
    coucher = midi + datetime.timedelta(minutes=720 - 4 * (lon - ha) - eqt)
    return lever.astimezone().replace(tzinfo=None), coucher.astimezone().replace(tzinfo=None)


def mode_soleil(maintenant=None):
    maintenant = maintenant or datetime.datetime.now()
    lever, coucher = soleil(maintenant.date())
    return "clair" if lever <= maintenant < coucher else "sombre"


# --- Actions -------------------------------------------------------------------------------
def executer(action):
    t = action.get("type")
    try:
        if t == "mode":
            m = action.get("mode", "aucun")
            subprocess.run(["nounoursos-concentration", "desactiver"] if m == "aucun" else
                           ["nounoursos-concentration", "activer", m], timeout=20)
        elif t == "theme":
            subprocess.run(["nounoursos-theme", "mode", action.get("mode", "sombre")], timeout=60)
        elif t == "volume":
            subprocess.run(["nounoursos-controle", "volume", str(int(action.get("niveau", 30)))], timeout=10)
        elif t == "luminosite":
            subprocess.run(["nounoursos-controle", "luminosite", str(int(action.get("niveau", 50)))], timeout=10)
        elif t == "ndp":
            subprocess.run(["nounoursos-concentration", "ndp", "on" if action.get("actif") else "off"], timeout=10)
        elif t == "energie":
            subprocess.run(["powerprofilesctl", "set", action.get("profil", "balanced")], timeout=10)
        elif t == "wifi":
            subprocess.run(["nmcli", "radio", "wifi", "on" if action.get("actif") else "off"], timeout=10)
        elif t == "lancer":
            subprocess.Popen(["kioclient", "exec", f"/usr/share/applications/{action.get('appli')}"],
                             start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif t == "notification":
            subprocess.Popen(["notify-send", "-a", "Automatisations", "-i", "nounoursos", "NounoursOS",
                              action.get("texte", "")])
    except (OSError, subprocess.TimeoutExpired):
        return False
    return True


# --- Moteur ----------------------------------------------------------------------------------
class Moteur:
    """Déclenche les règles sur un changement (front), jamais en boucle."""

    def __init__(self):
        self.avant = None
        self.procs = {}
        self.deja = {}               # règle « heure » → date du dernier déclenchement
        self.premier = True
        self.mode_auto = None

    def _declenche(self, q, e, maintenant):
        t = q["type"]
        a = self.avant
        if t == "connexion":
            return self.premier
        if t == "heure":
            try:
                h, m = (int(x) for x in q.get("heure", "00:00").split(":"))
            except ValueError:
                return False
            cible = maintenant.replace(hour=h, minute=m, second=0, microsecond=0)
            return maintenant.weekday() in q.get("jours", list(range(7))) and \
                cible <= maintenant < cible + datetime.timedelta(minutes=5)
        if a is None:
            return False
        if t == "secteur":
            return e["secteur"] is True and a["secteur"] is False
        if t == "batterie":
            return e["secteur"] is False and a["secteur"] is True
        if t == "batterie_faible":
            s = int(q.get("seuil", 20))
            return e["batterie"] is not None and a["batterie"] is not None and e["batterie"] < s <= a["batterie"] \
                and e["secteur"] is not True
        if t == "wifi":
            return bool(q.get("ssid")) and e["ssid"] == q["ssid"] and a["ssid"] != q["ssid"]
        return False

    def tic(self, maintenant=None, regles=None, etat_actuel=None):
        """Un passage ; renvoie la liste des règles déclenchées (ids)."""
        maintenant = maintenant or datetime.datetime.now()
        e = etat_actuel if etat_actuel is not None else etat()
        regles = regles if regles is not None else lire()
        avant_procs = dict(self.procs)
        for r in regles:                 # état des applis surveillées, une fois par passage
            nom = r.get("quand", {}).get("processus")
            if r.get("actif", True) and r.get("quand", {}).get("type") in ("appli", "appli_fermee") and nom:
                self.procs[nom] = processus(nom)
        faites = []
        for r in regles:
            if not r.get("actif", True):
                continue
            q = r.get("quand", {})
            t = q.get("type")
            ok = False
            if t in ("appli", "appli_fermee"):
                nom = q.get("processus", "")
                ouvert = self.procs.get(nom, False)
                avant = avant_procs.get(nom)
                ok = avant is not None and ((t == "appli" and ouvert and not avant) or
                                            (t == "appli_fermee" and avant and not ouvert))
            elif t == "heure":
                if self._declenche(q, e, maintenant) and self.deja.get(r["id"]) != maintenant.date():
                    self.deja[r["id"]] = maintenant.date()
                    ok = True
            else:
                ok = self._declenche(q, e, maintenant)
            if ok:
                for action in r.get("alors", []):
                    executer(action)
                faites.append(r["id"])
        self.avant = e
        self.premier = False
        return faites

    def theme_auto(self, maintenant=None, actif=None):
        """Thème clair le jour, sombre la nuit (si activé dans Apparence)."""
        if actif is None:
            actif = _conf_auto()
        if not actif:
            self.mode_auto = None
            return None
        m = mode_soleil(maintenant)
        if m != self.mode_auto:
            self.mode_auto = m
            executer({"type": "theme", "mode": m})
            return m
        return None


def _conf_auto():
    import configparser
    c = configparser.ConfigParser()
    c.read(os.path.join(CONFIG_DIR, "apparence.conf"))
    return c.get("main", "auto", fallback="false") == "true"
