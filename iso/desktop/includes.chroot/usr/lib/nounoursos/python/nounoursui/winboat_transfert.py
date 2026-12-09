"""Transférer ses applications Windows dans WinBoat.

Une application Windows ne se copie pas telle quelle (registre, services, licences) : on la
réinstalle dans le Windows de WinBoat avec winget, le gestionnaire de paquets de Windows.

  1. Le plan (~/.config/nounoursos/winboat-applis.json) liste les applications choisies, à
     l'installation de NounoursOS ou dans « Récupérer une installation ».
  2. Le script « Installer mes applications Windows.cmd » est écrit dans ~/WinBoat : le dossier
     personnel est partagé avec Windows (\\\\host.lan\\Data), le script y est donc visible.
  3. Quand le Windows de WinBoat est prêt, NounoursOS le lance dedans d'un clic, par FreeRDP
     (RemoteApp), avec les identifiants enregistrés par WinBoat.
N'importe pas Qt.
"""
import json
import os
import re
import shutil
import subprocess
import time
import urllib.request

CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos")
PLAN = os.path.join(CONFIG, "winboat-applis.json")
# WinBoat 0.9 range sa machine dans ~/.winboat ; les versions d'avant dans ~/.local/share/winboat-app
WINBOAT = os.path.expanduser("~/.winboat")
ANCIEN = os.path.join(os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share")), "winboat-app")
COMPOSE = os.path.join(WINBOAT, "docker-compose.yml")
DOSSIER = os.path.expanduser("~/WinBoat")
SCRIPT = "Installer mes applications Windows.cmd"
SCRIPT_COURT = "installer-applis.cmd"        # même script, nom sans espace pour la ligne de commande RDP
# Ports du conteneur (RDP 3389, service invité 7148) : WinBoat en choisit un libre dans une plage
# (47300-47309 et 47280-47289 en 0.9). Lus avec « docker port », sinon dans le docker-compose.
PORTS_DEFAUT = {"3389/tcp": 47300, "7148/tcp": 47280}


def _compose():
    for d in (WINBOAT, ANCIEN):
        try:
            with open(os.path.join(d, "docker-compose.yml"), encoding="utf-8") as f:
                return f.read()
        except OSError:
            continue
    return ""


def port(interne):
    """Port de l'ordinateur relié au port « interne » du conteneur WinBoat (ex. « 3389/tcp »)."""
    try:
        out = subprocess.run(["docker", "port", "WinBoat", interne], capture_output=True, text=True,
                             timeout=5).stdout
        m = re.search(r":(\d+)\s*$", out.splitlines()[0]) if out.strip() else None
        if m:
            return int(m.group(1))
    except (OSError, subprocess.TimeoutExpired):
        pass
    num, proto = interne.split("/")
    m = re.search(rf"^\s*-\s*[\d.]*:?(\d+)(?:-\d+)?:{num}(?:/{proto})?\s*$", _compose(), re.M)
    if m:
        return int(m.group(1))
    return PORTS_DEFAUT[interne]


# --- Plan -----------------------------------------------------------------------------------
def lire_plan():
    try:
        with open(PLAN, encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) and isinstance(d.get("applis"), list) else None
    except (OSError, ValueError):
        return None


def ecrire_plan(applis, origine="Windows"):
    """applis : [{nom, winget}] (winget None : recherche par le nom dans Windows)."""
    os.makedirs(CONFIG, exist_ok=True)
    ancien = lire_plan() or {"applis": []}
    vus = {a["nom"] for a in ancien["applis"]}
    applis = ancien["applis"] + [{"nom": a["nom"], "winget": a.get("winget")} for a in applis if a["nom"] not in vus]
    plan = {"origine": origine, "cree": int(time.time()), "fait": False, "applis": applis}
    with open(PLAN, "w", encoding="utf-8") as f:
        json.dump(plan, f, ensure_ascii=False, indent=1)
    ecrire_script(applis)
    return plan


def marquer_fait():
    plan = lire_plan()
    if plan:
        plan["fait"] = True
        with open(PLAN, "w", encoding="utf-8") as f:
            json.dump(plan, f, ensure_ascii=False, indent=1)


# --- Script Windows ---------------------------------------------------------------------------
def _cmd_echap(t):
    """Texte sûr dans un .cmd entre guillemets."""
    return re.sub(r'[%"^&|<>]', "", t).strip()


def script(applis):
    """Contenu du .cmd (fins de ligne Windows, UTF-8 avec chcp 65001)."""
    l = ["@echo off", "chcp 65001 >nul", "title NounoursOS - Installation de vos applications Windows",
         "setlocal EnableDelayedExpansion",
         'set "JOURNAL=%~dp0Journal de l\'installation.txt"',
         'echo Installation de vos applications Windows (preparee par NounoursOS) > "%JOURNAL%"',
         "echo.", "echo   NounoursOS installe vos applications Windows dans WinBoat.",
         "echo   Laissez cette fenetre ouverte : cela peut prendre un moment.", "echo.",
         "where winget >nul 2>nul",
         "if errorlevel 1 (",
         "  echo   winget est absent : mise a jour de l'App Installer...",
         "  powershell -NoProfile -ExecutionPolicy Bypass -Command \"Add-AppxPackage -RegisterByFamilyName "
         "-MainPackage Microsoft.DesktopAppInstaller_8wekyb3d8bbwe\" >nul 2>nul",
         ")",
         "winget source update >nul 2>nul",
         "set /a OK=0", "set /a RATE=0", ""]
    for a in applis:
        nom = _cmd_echap(a["nom"])
        if a.get("winget"):
            ident = re.sub(r"[^A-Za-z0-9._+-]", "", a["winget"])
            cible = f'--id "{ident}" --exact'
        else:
            cible = f'--name "{nom}" --exact'
        l += [f'echo   - {nom}',
              f'winget install {cible} --silent --accept-package-agreements --accept-source-agreements '
              f'--disable-interactivity >> "%JOURNAL%" 2>&1',
              'set "R=!errorlevel!"',
              # winget renvoie des codes négatifs : on teste la valeur exacte.
              # -1978335189 (0x8A15002B) : déjà installé, c'est donc réussi.
              'if "!R!"=="0" (set /a OK+=1) else if "!R!"=="-1978335189" (set /a OK+=1) else ('
              f'set /a RATE+=1 & echo       pas trouvee : a installer a la main & echo ECHEC {nom} >> "%JOURNAL%")']
    l += ["", "echo.", "echo   Termine : !OK! installee(s), !RATE! a faire a la main.",
          'echo   Le detail est dans « Journal de l\'installation.txt », dans le dossier WinBoat.',
          'echo FIN : !OK! ok, !RATE! a la main >> "%JOURNAL%"',
          'echo fait > "%~dp0.installation-terminee"',
          "echo.", "pause"]
    return "\r\n".join(l) + "\r\n"


def ecrire_script(applis):
    os.makedirs(DOSSIER, exist_ok=True)
    for nom in (SCRIPT, SCRIPT_COURT):
        with open(os.path.join(DOSSIER, nom), "w", encoding="utf-8", newline="") as f:
            f.write(script(applis))
    lisez = os.path.join(DOSSIER, "Lisez-moi.txt")
    with open(lisez, "w", encoding="utf-8") as f:
        f.write("Ce dossier est partagé entre NounoursOS et le Windows de WinBoat.\n\n"
                f"« {SCRIPT} » installe dans Windows les applications que vous avez choisi de garder :\n"
                + "".join(f"  - {a['nom']}\n" for a in applis) +
                "\nNounoursOS le lance pour vous dès que Windows est prêt dans WinBoat. Vous pouvez aussi "
                "l'ouvrir vous-même dans Windows : Réseau › host.lan › Data › WinBoat.\n")


# --- WinBoat ------------------------------------------------------------------------------------
def installe():
    return bool(shutil.which("winboat")) or os.path.exists("/opt/winboat") or os.path.isdir(WINBOAT) or os.path.isdir(ANCIEN)


def identifiants():
    """(utilisateur, mot de passe) de la machine Windows de WinBoat, lus dans son docker-compose."""
    texte = _compose()
    if not texte:
        return None

    def valeur(cle):
        m = re.search(rf"^\s*{cle}:\s*(.+?)\s*$", texte, re.M)
        return m.group(1).strip().strip('"').strip("'") if m else None
    u, p = valeur("USERNAME"), valeur("PASSWORD")
    return (u, p) if u and p else None


def windows_pret(delai=3):
    """Le service invité de WinBoat répond : Windows est installé et démarré."""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port('7148/tcp')}/health", timeout=delai) as r:
            return r.status == 200
    except Exception:
        return False


def freerdp():
    # Celui de Flathub d'abord : RemoteApp plante avec FreeRDP 3.15 de Debian sous Wayland
    if os.access("/usr/lib/nounoursos/winboat/xfreerdp3", os.X_OK):
        return ["/usr/lib/nounoursos/winboat/xfreerdp3"]
    for c in ("xfreerdp3", "xfreerdp", "sdl-freerdp3"):
        if shutil.which(c):
            return [c]
    if shutil.which("flatpak"):
        try:
            if subprocess.run(["flatpak", "info", "com.freerdp.FreeRDP"], capture_output=True,
                              timeout=10).returncode == 0:
                return ["flatpak", "run", "--command=xfreerdp", "com.freerdp.FreeRDP"]
        except (OSError, subprocess.TimeoutExpired):
            pass
    return None


def commande_lancement():
    """Commande FreeRDP qui ouvre le script dans Windows (None si quelque chose manque)."""
    ids, rdp = identifiants(), freerdp()
    if not ids or not rdp:
        return None
    u, p = ids
    chemin = "\\\\host.lan\\Data\\WinBoat\\" + SCRIPT_COURT
    # Même forme que WinBoat pour ses applications : /app:program:<exe>,name:<nom>,cmd:"<arguments>"
    return rdp + [f"/u:{u}", f"/p:{p}", "/v:127.0.0.1", f"/port:{port('3389/tcp')}", "/cert:ignore", "/sec:tls",
                  "+clipboard", "-wallpaper", "/wm-class:winboat-NounoursOS",
                  f'/app:program:C:\\Windows\\System32\\cmd.exe,name:Installation NounoursOS,cmd:"/c {chemin}"']


def etat():
    """« sans-plan », « fait », « sans-winboat », « windows-pas-pret », « pret »."""
    plan = lire_plan()
    if not plan or not plan["applis"]:
        return "sans-plan"
    if plan.get("fait") or os.path.exists(os.path.join(DOSSIER, ".installation-terminee")):
        return "fait"
    if not installe() or not identifiants():
        return "sans-winboat"
    return "pret" if windows_pret() else "windows-pas-pret"


def lancer():
    cmd = commande_lancement()
    if not cmd:
        return False
    plan = lire_plan()
    if plan:
        ecrire_script(plan["applis"])
    subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return True
