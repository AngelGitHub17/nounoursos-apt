"""Temps d'écran : combien de temps chaque application reste au premier plan (sans Qt).

Le script KWin « nounoursos-tempsecran » appelle Active(classe) à chaque changement de fenêtre ;
le service (nounoursos-tempsecran, activé par D-Bus) cumule les secondes par jour et par application
dans ~/.local/share/nounoursos/tempsecran.db. Le temps ne compte pas quand l'écran est verrouillé
ou que personne n'a touché l'ordinateur depuis 5 minutes. Rien ne quitte l'ordinateur.
"""
import configparser
import datetime as dt
import glob
import os
import sqlite3
import time

BASE = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "nounoursos",
                    "tempsecran.db")
INACTIF = 300          # secondes sans activité : on arrête de compter
GARDER_JOURS = 90


def connexion(chemin=None):
    chemin = chemin or BASE
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    c = sqlite3.connect(chemin, timeout=5)
    c.execute("CREATE TABLE IF NOT EXISTS temps (jour TEXT, appli TEXT, secondes INTEGER, "
              "PRIMARY KEY (jour, appli))")
    return c


def ajouter(c, appli, secondes, quand=None):
    if not appli or secondes <= 0:
        return
    jour = (quand or dt.date.today()).isoformat()
    c.execute("INSERT INTO temps VALUES (?, ?, ?) ON CONFLICT(jour, appli) DO UPDATE SET secondes = secondes + ?",
              (jour, appli, int(secondes), int(secondes)))
    c.commit()


def nettoyer(c):
    limite = (dt.date.today() - dt.timedelta(days=GARDER_JOURS)).isoformat()
    c.execute("DELETE FROM temps WHERE jour < ?", (limite,))
    c.commit()


def jour(c, quand=None):
    """[(appli, secondes)] du jour, la plus utilisée d'abord."""
    j = (quand or dt.date.today()).isoformat()
    return c.execute("SELECT appli, secondes FROM temps WHERE jour = ? ORDER BY secondes DESC", (j,)).fetchall()


def semaine(c, fin=None):
    """[(date, secondes)] des 7 derniers jours, du plus ancien au plus récent."""
    fin = fin or dt.date.today()
    res = []
    for i in range(6, -1, -1):
        d = fin - dt.timedelta(days=i)
        s = c.execute("SELECT COALESCE(SUM(secondes), 0) FROM temps WHERE jour = ?", (d.isoformat(),)).fetchone()[0]
        res.append((d, s))
    return res


def effacer(c):
    c.execute("DELETE FROM temps")
    c.commit()


_NOMS = {}


def nom_appli(classe):
    """« org.kde.dolphin » → « Fichiers » (nom du menu), sinon la classe embellie."""
    if not _NOMS:
        dossiers = [os.path.expanduser("~/.local/share/applications"), "/usr/local/share/applications",
                    "/usr/share/applications", "/var/lib/flatpak/exports/share/applications"]
        for d in reversed(dossiers):              # les premiers dossiers ont priorité
            for f in glob.glob(os.path.join(d, "*.desktop")):
                cp = configparser.RawConfigParser(strict=False, interpolation=None)
                try:
                    cp.read(f, encoding="utf-8")
                    e = cp["Desktop Entry"]
                except (configparser.Error, KeyError, UnicodeDecodeError):
                    continue
                nom = e.get("Name")
                if not nom:
                    continue
                ident = os.path.basename(f)[:-8].lower()
                _NOMS[ident] = nom
                if e.get("StartupWMClass"):
                    _NOMS[e["StartupWMClass"].lower()] = nom
                if e.get("Exec"):
                    _NOMS.setdefault(os.path.basename(e["Exec"].split()[0]).lower(), nom)
    c = classe.lower()
    for cle in (c, c.split(".")[-1], c.replace(" ", "-")):
        if cle in _NOMS:
            return _NOMS[cle]
    for cle, nom in _NOMS.items():
        if cle.endswith("." + c):
            return nom
    return classe.split(".")[-1].replace("-", " ").capitalize()


def duree(s):
    h, m = divmod(int(s) // 60, 60)
    if h:
        return f"{h} h {m:02d}"
    return f"{m} min" if m else "moins d'une minute"


class Compteur:
    """Logique du service : une application à la fois, temps coupé si verrouillé ou inactif."""

    def __init__(self, c, inactif=None, maintenant=time.monotonic):
        self.c = c
        self.appli = ""
        self.depuis = None
        self.inactif = inactif or (lambda: False)
        self.maintenant = maintenant

    def _clore(self):
        if self.appli and self.depuis is not None:
            ajouter(self.c, self.appli, self.maintenant() - self.depuis)
        self.depuis = self.maintenant()

    def active(self, classe):
        self._clore()
        self.appli = classe or ""

    def tic(self):
        """Toutes les minutes : enregistre le temps écoulé (rien si l'ordinateur est inactif)."""
        if self.inactif():
            self.depuis = self.maintenant()
            return
        self._clore()
