"""Contrôle parental NounoursOS (sans Qt) : règles, décompte du temps d'écran, décisions.

Règles : /etc/nounoursos/parental.json (écrit par Paramètres via pkexec)
  {"comptes": {"leo": {"actif": true, "semaine": 120, "weekend": 180, "debut": "08:00", "fin": "20:30",
                        "applis": ["steam", "discord"], "filtre_web": true}}}
  semaine/weekend : minutes par jour (0 = pas de limite).
Temps utilisé : /var/lib/nounoursos/parental/<compte>.json  {"2026-11-30": secondes, …}
"""
import datetime
import json
import os

REGLES = "/etc/nounoursos/parental.json"
USAGE = "/var/lib/nounoursos/parental"
AVERTIR = (10, 2)            # minutes restantes auxquelles prévenir


def lire_regles(chemin=REGLES):
    try:
        with open(chemin, encoding="utf-8") as f:
            d = json.load(f)
        return d.get("comptes", {}) if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def valider(d):
    """Vérifie et nettoie des règles reçues (Paramètres → root). Lève ValueError si invalide."""
    if not isinstance(d, dict) or not isinstance(d.get("comptes"), dict):
        raise ValueError("format")
    propre = {}
    for nom, r in d["comptes"].items():
        if not isinstance(nom, str) or not nom.replace("-", "").replace("_", "").replace(".", "").isalnum():
            raise ValueError(f"compte {nom!r}")
        hm = lambda s: datetime.datetime.strptime(str(s), "%H:%M").strftime("%H:%M")
        propre[nom] = {"actif": bool(r.get("actif", True)),
                       "semaine": max(0, min(1440, int(r.get("semaine", 0)))),
                       "weekend": max(0, min(1440, int(r.get("weekend", 0)))),
                       "debut": hm(r.get("debut", "00:00")), "fin": hm(r.get("fin", "23:59")),
                       "applis": [str(a).strip()[:60] for a in r.get("applis", []) if str(a).strip()][:50],
                       "filtre_web": bool(r.get("filtre_web", False))}
    return {"comptes": propre}


def lire_usage(compte, dossier=USAGE):
    try:
        with open(os.path.join(dossier, f"{compte}.json"), encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def ajouter_usage(compte, secondes, jour=None, dossier=USAGE):
    jour = (jour or datetime.date.today()).isoformat()
    u = lire_usage(compte, dossier)
    u[jour] = int(u.get(jour, 0)) + int(secondes)
    limite = (datetime.date.fromisoformat(jour) - datetime.timedelta(days=35)).isoformat()
    u = {k: v for k, v in u.items() if k >= limite}          # 5 semaines d'historique
    os.makedirs(dossier, exist_ok=True)
    tmp = os.path.join(dossier, f".{compte}.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(u, f)
    os.chmod(tmp, 0o644)
    os.replace(tmp, os.path.join(dossier, f"{compte}.json"))
    return u[jour]


def limite_du_jour(r, jour):
    return r["weekend"] if jour.weekday() >= 5 else r["semaine"]


def dans_horaires(r, maintenant):
    d, f = r.get("debut", "00:00"), r.get("fin", "23:59")
    h = maintenant.strftime("%H:%M")
    return d <= h < f if d <= f else (h >= d or h < f)


def decision(r, utilise_s, maintenant):
    """→ ("ok", minutes restantes ou None) | ("avertir", minutes) | ("fin", raison)."""
    if not r.get("actif", True):
        return ("ok", None)
    if not dans_horaires(r, maintenant):
        return ("fin", f"L'ordinateur est disponible de {r['debut']} à {r['fin']}.")
    lim = limite_du_jour(r, maintenant.date())
    restant = None
    if lim:
        restant = lim - utilise_s // 60
        if restant <= 0:
            return ("fin", "Le temps d'écran d'aujourd'hui est écoulé.")
    fin_h = datetime.datetime.combine(maintenant.date(), datetime.datetime.strptime(r["fin"], "%H:%M").time())
    if r["debut"] <= r["fin"] and fin_h > maintenant:
        avant_fin = int((fin_h - maintenant).total_seconds() // 60)
        restant = avant_fin if restant is None else min(restant, avant_fin)
    if restant is not None and restant <= AVERTIR[0]:
        return ("avertir", restant)
    return ("ok", restant)


def semaine(compte, jour=None, dossier=USAGE):
    """Minutes par jour sur les 7 derniers jours : [(date, minutes)]."""
    jour = jour or datetime.date.today()
    u = lire_usage(compte, dossier)
    return [((jour - datetime.timedelta(days=i)), int(u.get((jour - datetime.timedelta(days=i)).isoformat(), 0)) // 60)
            for i in range(6, -1, -1)]
