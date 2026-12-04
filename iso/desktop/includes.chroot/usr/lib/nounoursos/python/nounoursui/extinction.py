"""Extinction programmée : « éteins l'ordinateur dans 1 heure », « à 23 h ».

Passe par logind (shutdown +N / HH:MM), autorisé sans mot de passe à l'utilisateur de la session.
Cinq minutes avant, une notification propose d'annuler. N'importe pas Qt.
"""
import datetime as dt
import re
import subprocess

ALERTE = "nounoursos-extinction-alerte"


def _run(cmd, timeout=10):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired):
        return None


def etat():
    """Heure d'extinction prévue (datetime) ou None."""
    r = _run(["busctl", "get-property", "org.freedesktop.login1", "/org/freedesktop/login1",
              "org.freedesktop.login1.Manager", "ScheduledShutdown"])
    m = re.search(r'"(\w+)"\s+(\d+)', r.stdout if r else "")
    if not m or m.group(1) not in ("poweroff", "dry-poweroff") or int(m.group(2)) == 0:
        return None
    return dt.datetime.fromtimestamp(int(m.group(2)) / 1e6)


def programmer(moment, maintenant=None):
    """Éteint l'ordinateur à `moment` (datetime). Renvoie (ok, message)."""
    maintenant = maintenant or dt.datetime.now()
    minutes = max(1, round((moment - maintenant).total_seconds() / 60))
    r = _run(["shutdown", "-P", f"+{minutes}", "Extinction programmée par NounoursOS"])
    if not r or r.returncode != 0:
        return False, "L'extinction n'a pas pu être programmée (" + ((r.stderr or "").strip() if r else "logind") + ")."
    # Rappel cinq minutes avant, avec un bouton pour annuler
    _run(["systemctl", "--user", "stop", f"{ALERTE}.timer"])
    if minutes > 6:
        _run(["systemd-run", "--user", f"--unit={ALERTE}", f"--on-active={(minutes - 5) * 60}s",
              "--description=Extinction programmée : prévenir 5 minutes avant",
              "/usr/bin/nounoursos-extinction", "prevenir"])
    return True, "L'ordinateur s'éteindra " + libelle(maintenant + dt.timedelta(minutes=minutes), maintenant) + "."


def annuler():
    _run(["systemctl", "--user", "stop", f"{ALERTE}.timer"])
    r = _run(["shutdown", "-c"])
    return bool(r and r.returncode == 0)


def libelle(moment, maintenant=None):
    maintenant = maintenant or dt.datetime.now()
    jour = "" if moment.date() == maintenant.date() else (
        "demain " if moment.date() == maintenant.date() + dt.timedelta(days=1) else moment.strftime("le %d/%m "))
    return f"{jour}à {moment.strftime('%H:%M')}"


def prevenir():
    """Cinq minutes avant : notification avec « Annuler »."""
    r = _run(["notify-send", "-a", "Extinction", "-i", "system-shutdown", "-u", "critical", "--wait",
              "--action=annuler=Annuler l'extinction", "L'ordinateur s'éteint dans 5 minutes",
              "Enregistrez votre travail."], timeout=400)
    if r and r.stdout.strip() == "annuler":
        annuler()
        _run(["notify-send", "-a", "Extinction", "-i", "system-shutdown", "Extinction annulée"])
