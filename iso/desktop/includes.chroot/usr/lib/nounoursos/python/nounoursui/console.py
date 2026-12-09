"""Mode Console NounoursOS : l'ordinateur devient une console de salon, pilotée à la manette.

Interface : ES-DE (EmulationStation Desktop Edition, licence MIT), AppImage officielle téléchargée telle
quelle depuis es-de.org (somme MD5 du flux de versions vérifiée), rangée dans le dossier du compte.
Émulateurs : RetroArch et les cœurs libretro de Debian (NES, Super Nintendo, Game Boy, GBA, Mega Drive,
Master System, Game Gear, DS…), plus, au choix, les émulateurs Flathub des consoles récentes (PlayStation 1/2,
PSP, Nintendo 64, GameCube/Wii, Dreamcast), installés pour le compte seul (sans mot de passe).
Les jeux PC (Steam, Lutris, Heroic, Minecraft) apparaissent aussi dans la console.

Deux façons de l'utiliser : en plein écran depuis le bureau (« Passer en mode Console »), ou en session
« NounoursOS Console » choisie à l'écran de connexion (cage : rien d'autre que la console).
N'importe pas Qt.
"""
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import urllib.request

HOME = os.path.expanduser("~")
DOSSIER = os.path.join(HOME, ".local", "share", "nounoursos", "console")
APPIMAGE = os.path.join(DOSSIER, "ES-DE.AppImage")
ETAT = os.path.join(DOSSIER, "es-de.json")
ESDE = os.path.join(HOME, "ES-DE")                  # dossier de réglages d'ES-DE (son emplacement par défaut)
ROMS = os.path.join(HOME, "Jeux", "Consoles")
BIOS = os.path.join(HOME, "Jeux", "BIOS")
FLUX = "https://gitlab.com/es-de/emulationstation-de/-/raw/master/latest_release.json"
COEURS = "/usr/lib/x86_64-linux-gnu/libretro"
MARQUE = "# NounoursOS Console"                    # en tête des lanceurs de jeux PC générés
UA = "NounoursOS-Console/1.0"

# Paquets Debian installés par le helper (« console ») : liste fermée, la même que dans le helper
PAQUETS = ["retroarch", "libretro-core-info", "libretro-nestopia", "libretro-snes9x", "libretro-gambatte",
           "libretro-mgba", "libretro-genesisplusgx", "libretro-desmume", "libretro-beetle-vb",
           "libretro-beetle-wswan", "cage"]

# Émulateurs Flathub (consoles récentes), installés avec « flatpak --user »
FLATPAKS = [
    ("org.duckstation.DuckStation", "DuckStation", "PlayStation"),
    ("net.pcsx2.PCSX2", "PCSX2", "PlayStation 2"),
    ("org.ppsspp.PPSSPP", "PPSSPP", "PSP"),
    ("com.github.Rosalie241.RMG", "Rosalie's Mupen GUI", "Nintendo 64"),
    ("org.DolphinEmu.dolphin-emu", "Dolphin", "GameCube et Wii"),
    ("net.kuribo64.melonDS", "melonDS", "Nintendo DS"),
    ("org.flycast.Flycast", "Flycast", "Dreamcast"),
]

# Systèmes proposés : (nom ES-DE, nom affiché, émulateur par défaut d'ES-DE, choix possibles dans l'ordre).
# Un choix = (libellé exact de la commande dans es_systems.xml, besoin : « coeur:<nom> » ou « flatpak:<id> »).
# Quand l'émulateur par défaut d'ES-DE n'est pas installé, le premier choix présent est écrit dans
# gamelists/<système>/gamelist.xml (balise alternativeEmulator), comme le ferait le menu d'ES-DE.
SYSTEMES = [
    ("nes", "NES", "Mesen", [("Nestopia UE", "coeur:nestopia")]),
    ("famicom", "Famicom", "Mesen", [("Nestopia UE", "coeur:nestopia")]),
    ("snes", "Super Nintendo", "Snes9x - Current", [("Snes9x - Current", "coeur:snes9x")]),
    ("sfc", "Super Famicom", "Snes9x - Current", [("Snes9x - Current", "coeur:snes9x")]),
    ("gb", "Game Boy", "Gambatte", [("Gambatte", "coeur:gambatte"), ("mGBA", "coeur:mgba")]),
    ("gbc", "Game Boy Color", "Gambatte", [("Gambatte", "coeur:gambatte"), ("mGBA", "coeur:mgba")]),
    ("gba", "Game Boy Advance", "mGBA", [("mGBA", "coeur:mgba")]),
    ("nds", "Nintendo DS", "melonDS DS", [("melonDS (Standalone)", "flatpak:net.kuribo64.melonDS"),
                                          ("DeSmuME", "coeur:desmume")]),
    ("virtualboy", "Virtual Boy", "Beetle VB", [("Beetle VB", "coeur:mednafen_vb")]),
    ("megadrive", "Mega Drive", "Genesis Plus GX", [("Genesis Plus GX", "coeur:genesis_plus_gx")]),
    ("mastersystem", "Master System", "Genesis Plus GX", [("Genesis Plus GX", "coeur:genesis_plus_gx")]),
    ("gamegear", "Game Gear", "Genesis Plus GX", [("Genesis Plus GX", "coeur:genesis_plus_gx")]),
    ("segacd", "Mega-CD", "Genesis Plus GX", [("Genesis Plus GX", "coeur:genesis_plus_gx")]),
    ("wonderswan", "WonderSwan", "Beetle Cygne", [("Beetle Cygne", "coeur:mednafen_wswan")]),
    ("wonderswancolor", "WonderSwan Color", "Beetle Cygne", [("Beetle Cygne", "coeur:mednafen_wswan")]),
    ("psx", "PlayStation", "Beetle PSX", [("DuckStation (Standalone)", "flatpak:org.duckstation.DuckStation")]),
    ("ps2", "PlayStation 2", "PCEE2", [("PCSX2 (Standalone)", "flatpak:net.pcsx2.PCSX2")]),
    ("psp", "PSP", "PPSSPP", [("PPSSPP (Standalone)", "flatpak:org.ppsspp.PPSSPP")]),
    ("n64", "Nintendo 64", "Mupen64Plus-Next",
     [("Rosalie's Mupen GUI (Standalone)", "flatpak:com.github.Rosalie241.RMG")]),
    ("gc", "GameCube", "Dolphin", [("Dolphin (Standalone)", "flatpak:org.DolphinEmu.dolphin-emu")]),
    ("wii", "Wii", "Dolphin", [("Dolphin (Standalone)", "flatpak:org.DolphinEmu.dolphin-emu")]),
    ("dreamcast", "Dreamcast", "Flycast", [("Flycast (Standalone)", "flatpak:org.flycast.Flycast")]),
]
# Jeux PC : système ES-DE de chaque bibliothèque (lanceurs .sh générés)
SYSTEMES_PC = {"Steam": "steam", "Lutris": "lutris"}
SYSTEME_PC_AUTRES = "desktop"


# --- État -------------------------------------------------------------------------------------------
def _lire_json(chemin, defaut):
    try:
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return defaut


def _ecrire(chemin, texte):
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    tmp = chemin + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(texte)
    os.replace(tmp, chemin)


def esde_installe():
    return os.access(APPIMAGE, os.X_OK)


def version_installee():
    return _lire_json(ETAT, {}).get("version") if esde_installe() else None


def coeur_present(nom):
    return os.path.exists(os.path.join(COEURS, f"{nom}_libretro.so"))


def flatpak_present(app):
    return any(os.path.exists(os.path.join(d, app)) for d in
               ("/var/lib/flatpak/exports/bin", os.path.join(HOME, ".local/share/flatpak/exports/bin")))


def besoin_ok(besoin):
    genre, nom = besoin.split(":", 1)
    return coeur_present(nom) if genre == "coeur" else flatpak_present(nom)


def emulateurs_debian():
    return bool(shutil.which("retroarch")) and coeur_present("nestopia")


def emulateurs_flatpak():
    return {app: flatpak_present(app) for app, _n, _s in FLATPAKS}


def session_disponible():
    return bool(shutil.which("cage")) and os.path.exists("/usr/share/wayland-sessions/nounoursos-console.desktop")


def compter_jeux():
    """{système: nombre de fichiers de jeu} pour les dossiers non vides."""
    out = {}
    if not os.path.isdir(ROMS):
        return out
    for s in sorted(os.listdir(ROMS)):
        d = os.path.join(ROMS, s)
        if os.path.isdir(d):
            n = sum(1 for f in os.listdir(d) if not f.startswith(".") and f != "systeminfo.txt"
                    and not f.endswith((".txt", ".xml")))
            if n:
                out[s] = n
    return out


def etat():
    return {"esde": esde_installe(), "version": version_installee(), "debian": emulateurs_debian(),
            "flatpak": emulateurs_flatpak(), "session": session_disponible(), "roms": ROMS,
            "jeux": compter_jeux()}


# --- Installation d'ES-DE -----------------------------------------------------------------------------
def derniere_version(delai=20):
    """(version, url, md5) de l'AppImage Linux x86-64 la plus récente, d'après le flux officiel d'ES-DE."""
    req = urllib.request.Request(FLUX, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=delai) as r:
        d = json.load(r)
    st = d["stable"]
    for p in st.get("packages", []):
        if p.get("name") == "LinuxAppImage":
            return st["version"], p["url"], p["md5"].lower()
    raise RuntimeError("Le flux d'ES-DE ne propose pas d'AppImage pour Linux.")


def mise_a_jour_disponible():
    try:
        v = derniere_version(delai=8)[0]
    except Exception:
        return None
    return v if esde_installe() and v != version_installee() else None


def installer_esde(rappel=None):
    """Télécharge l'AppImage officielle d'ES-DE (non modifiée) et vérifie sa somme MD5."""
    rappel = rappel or (lambda texte, frac: None)
    rappel("Recherche de la dernière version d'ES-DE…", 0.0)
    version, url, md5 = derniere_version()
    if not url.startswith("https://"):
        raise RuntimeError("Adresse de téléchargement refusée.")
    os.makedirs(DOSSIER, exist_ok=True)
    part = APPIMAGE + ".part"
    h = hashlib.md5()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r, open(part, "wb") as f:
        total = int(r.headers.get("Content-Length") or 0)
        lu = 0
        while True:
            bloc = r.read(1 << 20)
            if not bloc:
                break
            f.write(bloc)
            h.update(bloc)
            lu += len(bloc)
            rappel(f"Téléchargement d'ES-DE {version}… {lu >> 20} Mo", (lu / total) if total else 0.0)
    if h.hexdigest() != md5:
        os.unlink(part)
        raise RuntimeError("Le fichier téléchargé est abîmé (somme MD5 différente). Réessayez.")
    os.chmod(part, 0o755)
    os.replace(part, APPIMAGE)
    _ecrire(ETAT, json.dumps({"version": version, "md5": md5}, indent=1))
    rappel("Réglages de la console…", 1.0)
    configurer()
    return version


# --- Réglages d'ES-DE ---------------------------------------------------------------------------------
def _reglages_esde():
    """Réglages posés au premier lancement (jamais écrasés ensuite : l'utilisateur garde ses choix)."""
    return [("string", "ROMDirectory", ROMS), ("string", "ApplicationLanguage", "fr_FR"),
            ("bool", "ShowQuitMenu", "true"), ("string", "ApplicationUpdaterFrequency", "never"),
            ("bool", "SplashScreen", "true"), ("bool", "InputOnlyFirstController", "false")]


def configurer():
    """Dossiers de jeux, réglages d'ES-DE, émulateurs choisis, RetroArch en plein écran, jeux PC."""
    os.makedirs(BIOS, exist_ok=True)
    for s, nom, _d, _c in SYSTEMES:
        os.makedirs(os.path.join(ROMS, s), exist_ok=True)
        info = os.path.join(ROMS, s, "systeminfo.txt")
        if not os.path.exists(info):
            _ecrire(info, f"Placez ici vos jeux {nom} (sauvegardes de vos propres cartouches ou disques).\n")
    lisez = os.path.join(ROMS, "LISEZ-MOI.txt")
    if not os.path.exists(lisez):
        _ecrire(lisez, "Mode Console de NounoursOS\n\nChaque dossier correspond à une console : déposez-y vos jeux,\n"
                       "puis relancez la console. Les BIOS (PlayStation…) vont dans ~/Jeux/BIOS.\n"
                       "Vos jeux Steam, Lutris et Heroic apparaissent tout seuls.\n")
    reg = os.path.join(ESDE, "settings", "es_settings.xml")
    if not os.path.exists(reg):
        lignes = ['<?xml version="1.0"?>'] + [f'<{t} name="{k}" value="{_xml(v)}" />' for t, k, v in _reglages_esde()]
        _ecrire(reg, "\n".join(lignes) + "\n")
    choisir_emulateurs()
    retroarch_plein_ecran()
    synchroniser_jeux_pc()


def _xml(v):
    return (str(v).replace("&", "&amp;").replace('"', "&quot;").replace("<", "&lt;").replace(">", "&gt;"))


def emulateur_choisi(choix, defaut):
    """Libellé à écrire (None = garder l'émulateur par défaut d'ES-DE)."""
    for lib, besoin in choix:
        if besoin_ok(besoin):
            return None if lib == defaut else lib
    return None


def choisir_emulateurs():
    """Écrit alternativeEmulator dans chaque gamelist.xml (sans toucher à la liste des jeux)."""
    for s, _nom, defaut, choix in SYSTEMES:
        lib = emulateur_choisi(choix, defaut)
        chemin = os.path.join(ESDE, "gamelists", s, "gamelist.xml")
        try:
            with open(chemin, encoding="utf-8") as f:
                texte = f.read()
        except OSError:
            texte = '<?xml version="1.0"?>\n<gameList>\n</gameList>\n'
        m = re.search(r"<alternativeEmulator>.*?</alternativeEmulator>\s*", texte, re.S)
        if m and "<!-- nounoursos -->" not in m.group(0):
            continue                                   # choisi par l'utilisateur dans ES-DE : on n'y touche pas
        bloc = (f"<alternativeEmulator>\n\t<label>{_xml(lib)}</label>\n\t<!-- nounoursos -->\n</alternativeEmulator>\n"
                if lib else "")
        if m:
            nouveau = texte[:m.start()] + bloc + texte[m.end():]
        elif bloc:
            pos = texte.find("<gameList")
            nouveau = texte[:pos] + bloc + texte[pos:] if pos >= 0 else texte + bloc
        else:
            continue
        if nouveau != texte:
            _ecrire(chemin, nouveau)


def retroarch_plein_ecran():
    """Premier réglage de RetroArch : plein écran, français, menu à la manette (Start + Select)."""
    cfg = os.path.join(HOME, ".config", "retroarch", "retroarch.cfg")
    voulu = {"video_fullscreen": "true", "user_language": "2", "menu_driver": "ozone",
             "input_menu_toggle_gamepad_combo": "4", "pause_nonactive": "false",
             "system_directory": BIOS, "savefile_directory": os.path.join(HOME, "Jeux", "Sauvegardes"),
             "savestate_directory": os.path.join(HOME, "Jeux", "Sauvegardes")}
    try:
        with open(cfg, encoding="utf-8") as f:
            lignes = f.read().splitlines()
    except OSError:
        lignes = []
    presents = {l.split("=", 1)[0].strip() for l in lignes if "=" in l}
    ajout = [f'{k} = "{v}"' for k, v in voulu.items() if k not in presents]
    if ajout:
        os.makedirs(os.path.join(HOME, "Jeux", "Sauvegardes"), exist_ok=True)
        _ecrire(cfg, "\n".join(lignes + ajout) + "\n")


def _nom_fichier(nom):
    nom = re.sub(r'[\\/:*?"<>|\x00-\x1f]', " ", nom).strip().strip(".")
    return re.sub(r"\s+", " ", nom)[:120] or "Jeu"


def synchroniser_jeux_pc(jeux=None):
    """Lanceurs .sh des jeux PC dans les dossiers steam/lutris/desktop d'ES-DE, avec leur jaquette."""
    if jeux is None:
        try:
            from . import jeux_sources
            jeux = jeux_sources.tous()
        except Exception:
            jeux = []
    voulus = {}
    for j in jeux:
        if not j.get("lancer"):
            continue
        s = SYSTEMES_PC.get(j.get("source"), SYSTEME_PC_AUTRES)
        voulus[os.path.join(ROMS, s, _nom_fichier(j["nom"]) + ".sh")] = j
    # Lanceurs générés qui n'ont plus de jeu : retirés (jamais un fichier déposé par l'utilisateur)
    for s in set(SYSTEMES_PC.values()) | {SYSTEME_PC_AUTRES}:
        for f in glob.glob(os.path.join(ROMS, s, "*.sh")):
            if f not in voulus and _genere(f):
                os.unlink(f)
    for chemin, j in voulus.items():
        if os.path.exists(chemin) and not _genere(chemin):
            continue
        cmd = " ".join(_sh(a) for a in j["lancer"])
        _ecrire(chemin, f"#!/bin/sh\n{MARQUE} ({j.get('source', '')})\nexec {cmd}\n")
        os.chmod(chemin, 0o755)
        jaq = j.get("jaquette")
        if jaq and os.path.exists(jaq):
            s = os.path.basename(os.path.dirname(chemin))
            base = os.path.splitext(os.path.basename(chemin))[0]
            dest = os.path.join(ESDE, "downloaded_media", s, "covers", base + os.path.splitext(jaq)[1])
            if not os.path.exists(dest):
                os.makedirs(os.path.dirname(dest), exist_ok=True)
                shutil.copyfile(jaq, dest)
    return len(voulus)


def _genere(chemin):
    try:
        with open(chemin, encoding="utf-8", errors="replace") as f:
            return MARQUE in f.read(300)
    except OSError:
        return False


def _sh(a):
    return a if re.fullmatch(r"[\w@%+=:,./-]+", a) else "'" + a.replace("'", "'\\''") + "'"


# --- Lancement ----------------------------------------------------------------------------------------
def commande_esde():
    return [APPIMAGE, "--no-update-check"]


def environnement():
    env = dict(os.environ)
    # Pas de FUSE dans certains conteneurs : l'AppImage sait s'extraire elle-même
    if not os.path.exists("/dev/fuse"):
        env["APPIMAGE_EXTRACT_AND_RUN"] = "1"
    return env


def lancer(session=False):
    """Lance ES-DE au premier plan et attend sa fin. Code de sortie d'ES-DE."""
    if not esde_installe():
        raise RuntimeError("ES-DE n'est pas encore installé : Paramètres › Mode Console.")
    try:
        configurer()                     # nouveaux jeux PC, émulateurs installés depuis la dernière fois
    except OSError:
        pass
    concentration = not session and shutil.which("nounoursos-concentration")
    if concentration:
        subprocess.run(["nounoursos-concentration", "activer", "jeu"], capture_output=True, timeout=20)
    try:
        return subprocess.run(commande_esde(), env=environnement()).returncode
    finally:
        if concentration:
            subprocess.run(["nounoursos-concentration", "desactiver"], capture_output=True, timeout=20)


def installer_flatpaks(apps, rappel=None):
    """Émulateurs Flathub pour ce compte seulement (aucun mot de passe). Liste fermée : FLATPAKS."""
    connus = {a for a, _n, _s in FLATPAKS}
    apps = [a for a in apps if a in connus]
    if not apps:
        return 0
    subprocess.run(["flatpak", "remote-add", "--user", "--if-not-exists", "flathub",
                    "https://dl.flathub.org/repo/flathub.flatpakrepo"], capture_output=True)
    code = 0
    for i, a in enumerate(apps):
        if rappel:
            rappel(f"Installation de {dict((x, n) for x, n, _s in FLATPAKS)[a]}…", i / len(apps))
        code = subprocess.run(["flatpak", "install", "--user", "-y", "--noninteractive", "flathub", a]).returncode or code
    choisir_emulateurs()
    return code
