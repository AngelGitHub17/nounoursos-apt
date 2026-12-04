"""Rappels : « rappelle-moi demain à 9 h d'appeler Paul ».

Stockés dans ~/.local/share/nounoursos/rappels.json ; un minuteur utilisateur
(nounoursos-rappels.timer, chaque minute, rattrape les rappels manqués ordinateur éteint)
affiche ceux qui sont dus avec « C'est fait » et « Dans 10 minutes ». N'importe pas Qt.
"""
import datetime as dt
import json
import os
import re
import subprocess
import time
import unicodedata

FICHIER = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")),
                       "nounoursos", "rappels.json")
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "fevrier", "mars", "avril", "mai", "juin", "juillet", "aout", "septembre", "octobre",
        "novembre", "decembre"]
MOIS_AFFICHES = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre",
                 "novembre", "décembre"]
NOMBRES = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
           "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "quinze": 15, "vingt": 20, "trente": 30}


def _sans_accents(t):
    return unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode()


# --- Stockage -----------------------------------------------------------------------------
def lire():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            d = json.load(f)
        return [r for r in d if isinstance(r, dict) and "quand" in r and "texte" in r]
    except (OSError, ValueError):
        return []


def ecrire(rappels):
    os.makedirs(os.path.dirname(FICHIER), exist_ok=True)
    tmp = FICHIER + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(sorted(rappels, key=lambda r: r["quand"]), f, ensure_ascii=False, indent=1)
    os.replace(tmp, FICHIER)


def ajouter(texte, quand):
    rappels = lire()
    r = {"id": f"{int(time.time() * 1000)}", "texte": texte.strip() or "Rappel", "quand": int(quand)}
    rappels.append(r)
    ecrire(rappels)
    return r


def supprimer(ident):
    ecrire([r for r in lire() if r["id"] != ident])


def reporter(ident, minutes=10):
    rappels = lire()
    for r in rappels:
        if r["id"] == ident:
            r["quand"] = int(time.time()) + minutes * 60
            r.pop("affiche", None)
    ecrire(rappels)


def a_venir():
    return [r for r in lire() if not r.get("affiche")]


# --- Comprendre une phrase -------------------------------------------------------------------
def _nombre(t):
    return int(t) if t.isdigit() else NOMBRES.get(t)


def comprendre(phrase, maintenant=None):
    """(texte, moment) ou None.

    « demain à 9h appeler Paul », « vendredi à 14h30 réunion », « le 12 décembre de payer
    la facture », « dans 20 minutes de sortir le gâteau », « ce soir de sortir le chien »,
    « à 18h de lancer le live ».
    """
    maintenant = maintenant or dt.datetime.now()
    # Deux versions de la phrase, alignées caractère par caractère : l'une sans accents ni
    # majuscules pour comprendre, l'autre d'origine pour garder le texte du rappel tel quel.
    phrase = re.sub(r"\s+", " ", phrase.strip())
    t = "".join((_sans_accents(c.lower()) or c.lower())[:1] for c in phrase)
    m = re.match(r"(peux-tu |pourrais-tu |tu peux )?(me )?(rappelle[rz]?|rappel|previens|previen[ts]?|"
                 r"fais-moi penser)(-moi| moi)?\s*", t)
    debut = m.end() if m else 0
    texte_origine = list(phrase[debut:])
    jour = None
    heure = None
    reste = t[debut:]

    def retirer(motif):
        nonlocal reste
        m = re.search(motif, reste)
        if m:
            a, b = m.span()
            reste = reste[:a] + " " * (b - a) + reste[b:]
            texte_origine[a:b] = [" "] * (b - a)

    def texte():
        return _texte("".join(texte_origine))

    # Durée relative : « dans 20 minutes », « dans 2 heures », « dans 3 jours », « dans une heure »
    m = re.search(r"\bdans (\d+|\w+) (minutes?|min|heures?|h|jours?|semaines?)\b(?: et (\d+|demie?))?", reste)
    if m and _nombre(m.group(1)):
        n = _nombre(m.group(1))
        u = m.group(2)
        delta = (dt.timedelta(minutes=n) if u.startswith("min") else dt.timedelta(hours=n) if u.startswith("h")
                 else dt.timedelta(days=n) if u.startswith("jour") else dt.timedelta(weeks=n))
        if m.group(3):
            delta += dt.timedelta(minutes=30 if m.group(3).startswith("demi") else int(m.group(3)))
        moment = maintenant + delta
        retirer(re.escape(m.group(0)))
        if u.startswith(("jour", "semaine")):
            jour = moment.date()
        else:
            return texte(), moment.replace(second=0, microsecond=0)

    # Jour
    if jour is None:
        if re.search(r"\bapres-demain\b", reste):
            jour = maintenant.date() + dt.timedelta(days=2)
            retirer(r"\bapres-demain\b")
        elif re.search(r"\bdemain\b", reste):
            jour = maintenant.date() + dt.timedelta(days=1)
            retirer(r"\bdemain\b")
        elif re.search(r"\baujourd'?hui\b|\bce soir\b|\bcet apres-midi\b|\bce matin\b|\bcette nuit\b", reste):
            jour = maintenant.date()
            retirer(r"\baujourd'?hui\b")
    m = re.search(r"\b(?:le )?(\d{1,2}|1er|premier) (" + "|".join(MOIS) + r")(?: (\d{4}))?\b", reste)
    if jour is None and m:
        j = 1 if m.group(1) in ("1er", "premier") else int(m.group(1))
        mois = MOIS.index(m.group(2)) + 1
        annee = int(m.group(3)) if m.group(3) else maintenant.year
        try:
            jour = dt.date(annee, mois, j)
            if not m.group(3) and jour < maintenant.date():
                jour = dt.date(annee + 1, mois, j)
        except ValueError:
            return None
        retirer(re.escape(m.group(0)))
    m = re.search(r"\b(?:le )?(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?\b", reste)
    if jour is None and m:
        annee = int(m.group(3)) if m.group(3) else maintenant.year
        annee += 2000 if annee < 100 else 0
        try:
            jour = dt.date(annee, int(m.group(2)), int(m.group(1)))
            if not m.group(3) and jour < maintenant.date():
                jour = dt.date(annee + 1, int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
        retirer(re.escape(m.group(0)))
    m = re.search(r"\b(?:(?:ce|le) )?(" + "|".join(JOURS) + r")(?: prochain)?\b", reste)
    if jour is None and m:
        ecart = (JOURS.index(m.group(1)) - maintenant.weekday()) % 7 or 7
        jour = maintenant.date() + dt.timedelta(days=ecart)
        retirer(re.escape(m.group(0)))

    # Heure : « à 9h », « 14h30 », « à 18 heures », « à midi », « 9h du soir »
    m = re.search(r"\b(?:a |vers |pour )?(\d{1,2}) ?(?:h|heures?|:)(?: ?(\d{2}))?(?: (du matin|du soir|de l'apres-midi))?\b",
                  reste)
    if m:
        h, mn = int(m.group(1)), int(m.group(2) or 0)
        if m.group(3) in ("du soir", "de l'apres-midi") and h < 12:
            h += 12
        if h > 23 or mn > 59:
            return None
        heure = (h, mn)
        retirer(re.escape(m.group(0)))
    elif re.search(r"\b(?:a )?midi\b", reste):
        heure = (12, 0)
        retirer(r"\b(?:a )?midi\b")
    elif re.search(r"\b(?:a )?minuit\b", reste):
        heure = (0, 0)
        retirer(r"\b(?:a )?minuit\b")
    for motif, h in ((r"\b(?:ce |demain |le )?matin\b", (9, 0)), (r"\b(?:cet |l')?apres-midi\b", (14, 0)),
                     (r"\b(?:ce |le )?soir\b", (19, 0)), (r"\bcette nuit\b", (22, 0))):
        if re.search(motif, reste):
            heure = heure or h
            retirer(motif)

    if jour is None and heure is None:
        return None
    jour_donne = jour is not None
    heure = heure or (9, 0)
    jour = jour or maintenant.date()
    moment = dt.datetime.combine(jour, dt.time(*heure))
    if moment <= maintenant:
        if not jour_donne or (re.search(r"\d", phrase) and jour == maintenant.date()):
            moment += dt.timedelta(days=1)          # « à 8h » ou « à minuit » alors qu'il est 10h : demain
        else:
            return None
    return texte(), moment


def _texte(reste):
    t = re.sub(r"\s+", " ", reste).strip(" ,.")
    t = re.sub(r"^(de |d'|d’|qu'il faut |que je dois |que |pour |à |a |et )", "", t, flags=re.I)
    t = re.sub(r"(^| )(de|d'|à|a)$", "", t, flags=re.I).strip()
    return (t[:1].upper() + t[1:]) if t else "Rappel"


def libelle(moment, maintenant=None):
    """« aujourd'hui à 18:30 », « demain à 09:00 », « vendredi 12 décembre à 14:00 »."""
    maintenant = maintenant or dt.datetime.now()
    if isinstance(moment, (int, float)):
        moment = dt.datetime.fromtimestamp(moment)
    h = moment.strftime("%H:%M")
    ecart = (moment.date() - maintenant.date()).days
    if ecart == 0:
        return f"aujourd'hui à {h}"
    if ecart == 1:
        return f"demain à {h}"
    j = f"{JOURS[moment.weekday()]} {moment.day} {MOIS_AFFICHES[moment.month - 1]}"
    if moment.year != maintenant.year:
        j += f" {moment.year}"
    return f"{j} à {h}"


# --- Vérification (minuteur) -------------------------------------------------------------------
def verifier(maintenant=None):
    """Affiche les rappels dus (une seule fois chacun). Renvoie ceux affichés."""
    maintenant = maintenant or time.time()
    rappels = lire()
    dus = [r for r in rappels if r["quand"] <= maintenant + 20 and not r.get("affiche")]
    for r in dus:
        r["affiche"] = int(maintenant)
        # Notification avec boutons ; un processus à part attend la réponse
        subprocess.Popen(["nounoursos-rappels", "notifier", r["id"]], start_new_session=True,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if dus:
        # Les rappels affichés depuis plus d'un jour sont oubliés
        ecrire([r for r in rappels if not r.get("affiche") or r["affiche"] > maintenant - 86400])
    return dus


def notifier(ident):
    r = next((x for x in lire() if x["id"] == ident), None)
    if not r:
        return
    try:
        rep = subprocess.run(["notify-send", "-a", "Rappels", "-i", "appointment-soon", "-u", "critical",
                              "--action=fait=C'est fait", "--action=plus=Dans 10 minutes", "--wait",
                              "Rappel", r["texte"]], capture_output=True, text=True, timeout=3600).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        rep = ""
    if rep == "plus":
        reporter(ident, 10)
    elif rep == "fait":
        supprimer(ident)
