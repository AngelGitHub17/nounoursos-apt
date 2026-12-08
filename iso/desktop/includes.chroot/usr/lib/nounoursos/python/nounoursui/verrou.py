"""Verrouillage dynamique : l'ordinateur se verrouille quand le téléphone s'éloigne (sans Qt).

Le téléphone, appairé en Bluetooth, doit rester connecté à l'ordinateur. Quand la connexion se perd
plus de 30 secondes, la session se verrouille (une fois par éloignement). Réglages : verrou.conf
(actif, appareil = adresse Bluetooth). Service utilisateur : nounoursos-verrou-dynamique.
"""
import re
import subprocess
import time

INTERVALLE = 10
ABSENCES_AVANT_VERROU = 3          # 3 × 10 s


def _bt(*args, delai=8):
    try:
        return subprocess.run(["bluetoothctl", *args], capture_output=True, text=True, timeout=delai).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def appareils():
    """[(adresse, nom)] des appareils Bluetooth appairés."""
    sortie = _bt("devices", "Paired") or _bt("paired-devices")
    return [(m.group(1), m.group(2).strip()) for m in re.finditer(r"^Device ([0-9A-F:]{17}) (.+)$", sortie, re.M | re.I)]


def connecte(adresse):
    return bool(re.search(r"^\s*Connected:\s*yes", _bt("info", adresse), re.M | re.I))


def session_verrouillee():
    try:
        r = subprocess.run(["qdbus6", "org.freedesktop.ScreenSaver", "/ScreenSaver", "GetActive"],
                           capture_output=True, text=True, timeout=5)
        return r.stdout.strip() == "true"
    except (OSError, subprocess.TimeoutExpired):
        return False


def verrouiller():
    subprocess.run(["loginctl", "lock-session"], capture_output=True, timeout=10)


class Surveillance:
    """Machine à états : verrouille une fois quand le téléphone disparaît après avoir été là."""

    def __init__(self, est_connecte, verrouiller, est_verrouille=lambda: False):
        self.est_connecte, self.faire_verrou, self.est_verrouille = est_connecte, verrouiller, est_verrouille
        self.vu = False
        self.absences = 0
        self.fait = False

    def tic(self):
        if self.est_connecte():
            self.vu, self.absences, self.fait = True, 0, False
            return "present"
        if not self.vu:
            return "jamais-vu"                 # pas de verrou tant que le téléphone n'a pas été vu
        self.absences += 1
        if self.absences >= ABSENCES_AVANT_VERROU and not self.fait:
            self.fait = True
            if not self.est_verrouille():
                self.faire_verrou()
                return "verrouille"
        return "absent"


def main():
    import os
    import sys
    sys.path.insert(0, os.environ.get("NOUNOURSOS_PY", "/usr/lib/nounoursos/python"))
    from nounoursui import read_conf
    while True:
        conf = read_conf("verrou.conf", {"actif": "false", "appareil": ""})
        if conf.get("actif") != "true" or not conf.get("appareil"):
            return 0
        s = Surveillance(lambda: connecte(conf["appareil"]), verrouiller, session_verrouillee)
        appareil = conf["appareil"]
        while True:
            s.tic()
            time.sleep(INTERVALLE)
            c2 = read_conf("verrou.conf", {"actif": "false", "appareil": ""})
            if c2.get("actif") != "true" or c2.get("appareil") != appareil:
                break
