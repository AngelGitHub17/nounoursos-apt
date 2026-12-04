"""Santé du système : un coup d'œil sur ce qui pourrait poser problème.

Chaque vérification renvoie {cle, titre, etat, detail, action} :
  etat   : "ok", "attention" ou "info"
  action : section de Paramètres à ouvrir (ou None)
Tout se lit sans droits administrateur. N'importe pas Qt.
"""
import glob
import os
import re
import subprocess


def _cmd(args, timeout=10):
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _go(octets):
    return f"{octets / 1024 ** 3:.0f} Go" if octets >= 10 * 1024 ** 3 else f"{octets / 1024 ** 3:.1f} Go".replace(".", ",")


def espace():
    res = []
    vus = set()
    for point, nom in (("/", "Disque du système"), (os.path.expanduser("~"), "Dossier personnel")):
        try:
            s = os.statvfs(point)
        except OSError:
            continue
        if s.f_fsid in vus:
            continue
        vus.add(s.f_fsid)
        total, libre = s.f_blocks * s.f_frsize, s.f_bavail * s.f_frsize
        if not total:
            continue
        pct = libre * 100 / total
        etat = "attention" if pct < 10 or libre < 5 * 1024 ** 3 else "ok"
        res.append({"cle": "espace", "titre": "Espace libre" if not res else nom,
                    "etat": etat, "detail": f"{_go(libre)} libres sur {_go(total)} ({pct:.0f} %)"
                    + (" : faites un peu de place" if etat == "attention" else ""),
                    "action": "nettoyage" if etat == "attention" else None})
    return res


def disques(dump=None):
    """État SMART des disques, lu par UDisks (sans mot de passe)."""
    texte = dump if dump is not None else _cmd(["udisksctl", "dump"], timeout=15)
    res = []
    for bloc in re.split(r"\n(?=/org/freedesktop/UDisks2/drives/)", texte):
        if not bloc.startswith("/org/freedesktop/UDisks2/drives/"):
            continue
        modele = re.search(r"^\s+Model:[ \t]*(.+)$", bloc, re.M)
        modele = modele.group(1).strip() if modele else "Disque"
        amovible = re.search(r"^\s+Removable:\s*true", bloc, re.M)
        if amovible:
            continue
        ata = "UDisks2.Drive.Ata:" in bloc
        nvme = "UDisks2.NVMe.Controller:" in bloc
        if not (ata or nvme):
            continue
        defaut = None
        if ata:
            if re.search(r"^\s+SmartFailing:\s*true", bloc, re.M):
                defaut = "le disque annonce une panne prochaine : sauvegardez vos fichiers"
            secteurs = re.search(r"^\s+SmartNumBadSectors:\s*(\d+)", bloc, re.M)
            if not defaut and secteurs and int(secteurs.group(1)) > 0:
                defaut = f"{secteurs.group(1)} secteurs abîmés : surveillez-le et sauvegardez"
        if nvme:
            alerte = re.search(r"^\s+SmartCriticalWarning:[ \t]*(.*)$", bloc, re.M)
            if alerte and alerte.group(1).strip() not in ("", "[]"):
                noms = {"spare": "réserve épuisée", "temperature": "surchauffe", "degraded": "fiabilité en baisse",
                        "readonly": "passé en lecture seule", "volatile_mem": "mémoire tampon",
                        "pmr_readonly": "mémoire persistante"}
                lus = re.findall(r"[a-z_]+", alerte.group(1))
                defaut = "alerte du disque (" + ", ".join(noms.get(x, x) for x in lus) + ") : sauvegardez vos fichiers"
        temp = re.search(r"^\s+SmartTemperature:\s*([\d.]+)", bloc, re.M)
        detail = defaut or "en bon état"
        if temp and float(temp.group(1)) > 200:                 # UDisks donne des kelvins
            detail += f" · {float(temp.group(1)) - 273.15:.0f} °C"
        res.append({"cle": "disque", "titre": modele, "etat": "attention" if defaut else "ok", "detail": detail,
                    "action": "sauvegarde" if defaut else None})
    return res


def temperature(racine="/sys/class/hwmon"):
    noms = {"k10temp", "coretemp", "zenpower", "cpu_thermal", "acpitz", "thinkpad"}
    maxi = None
    for d in glob.glob(os.path.join(racine, "hwmon*")):
        try:
            with open(os.path.join(d, "name")) as f:
                if f.read().strip() not in noms:
                    continue
        except OSError:
            continue
        for t in glob.glob(os.path.join(d, "temp*_input")):
            try:
                with open(t) as f:
                    v = int(f.read().strip()) / 1000
            except (OSError, ValueError):
                continue
            if 5 < v < 130:
                maxi = v if maxi is None else max(maxi, v)
    if maxi is None:
        return []
    etat = "attention" if maxi >= 90 else "ok"
    return [{"cle": "temperature", "titre": "Température du processeur", "etat": etat,
             "detail": f"{maxi:.0f} °C" + (" : très chaud, vérifiez que les aérations ne sont pas bouchées"
                                           if etat == "attention" else ""), "action": None}]


def memoire(meminfo="/proc/meminfo"):
    try:
        with open(meminfo) as f:
            m = {l.split(":")[0]: int(l.split()[1]) * 1024 for l in f if len(l.split()) >= 2}
    except (OSError, ValueError):
        return []
    total, dispo = m.get("MemTotal", 0), m.get("MemAvailable", 0)
    if not total:
        return []
    swap = m.get("SwapTotal", 0) - m.get("SwapFree", 0)
    etat = "attention" if dispo < total * 0.08 else "ok"
    detail = f"{_go(total - dispo)} utilisés sur {_go(total)}"
    if swap > 512 * 1024 ** 2:
        detail += f" · {_go(swap)} sur le disque (échange)"
    if etat == "attention":
        detail += " : fermez des applications ou des onglets"
    return [{"cle": "memoire", "titre": "Mémoire", "etat": etat, "detail": detail, "action": None}]


def services():
    echecs = []
    for args in (["systemctl", "--failed", "--plain", "--no-legend", "--no-pager"],
                 ["systemctl", "--user", "--failed", "--plain", "--no-legend", "--no-pager"]):
        for l in _cmd(args).splitlines():
            if l.split():
                echecs.append(l.split()[0].replace(".service", "").replace(".mount", "").replace(".timer", ""))
    if not echecs:
        return [{"cle": "services", "titre": "Services du système", "etat": "ok", "detail": "tous fonctionnent",
                 "action": None}]
    return [{"cle": "services", "titre": "Services du système", "etat": "attention",
             "detail": f"{len(echecs)} en échec : " + ", ".join(echecs[:4]) + ("…" if len(echecs) > 4 else ""),
             "action": None}]


def demarrage(sortie=None, blame=None):
    texte = sortie if sortie is not None else _cmd(["systemd-analyze", "--no-pager"])
    m = re.search(r"=\s*(?:(\d+)min\s*)?([\d.]+)s", texte)
    if not m:
        return []
    secondes = int(m.group(1) or 0) * 60 + float(m.group(2))
    detail = f"{secondes:.0f} s".replace(".", ",") if secondes >= 10 else f"{secondes:.1f} s".replace(".", ",")
    etat = "ok" if secondes < 60 else "attention"
    if etat == "attention":
        lent = blame if blame is not None else _cmd(["systemd-analyze", "blame", "--no-pager"])
        noms = [l.split()[-1].replace(".service", "") for l in lent.splitlines()[:3] if l.split()]
        if noms:
            detail += " · le plus lent : " + ", ".join(noms)
    return [{"cle": "demarrage", "titre": "Démarrage", "etat": etat, "detail": detail, "action": "demarrage"}]


def batterie(racine="/sys/class/power_supply"):
    res = []
    for d in sorted(glob.glob(os.path.join(racine, "BAT*"))):
        def lire(n):
            try:
                with open(os.path.join(d, n)) as f:
                    return int(f.read().strip())
            except (OSError, ValueError):
                return None
        plein = lire("energy_full") or lire("charge_full")
        origine = lire("energy_full_design") or lire("charge_full_design")
        if not plein or not origine:
            continue
        sante = min(100, plein * 100 / origine)
        cycles = lire("cycle_count")
        etat = "attention" if sante < 70 else "ok"
        detail = f"{sante:.0f} % de sa capacité d'origine" + (f" · {cycles} cycles" if cycles else "")
        if etat == "attention":
            detail += " : elle s'use, limitez la charge à 80 %"
        res.append({"cle": "batterie", "titre": "Batterie", "etat": etat, "detail": detail, "action": "batterie"})
    return res


def mises_a_jour(nombre):
    if nombre is None:
        return []
    return [{"cle": "maj", "titre": "Mises à jour", "etat": "attention" if nombre else "ok",
             "detail": (f"{nombre} en attente" if nombre else "le système est à jour"),
             "action": "maj" if nombre else None}]


def verifications(nombre_maj=None):
    res = []
    for f in (espace, disques, temperature, memoire, batterie, services, demarrage):
        try:
            res += f()
        except Exception:                # une vérification ratée ne doit pas empêcher les autres
            continue
    return mises_a_jour(nombre_maj) + res
