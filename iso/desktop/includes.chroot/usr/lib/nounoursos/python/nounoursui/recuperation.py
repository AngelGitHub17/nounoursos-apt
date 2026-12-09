"""Récupérer une installation : fichiers, applications et réglages d'un autre système.

Sources possibles :
  - une partition Windows (NTFS, ouverte en lecture seule) ;
  - une partition Linux (ext4, Btrfs, XFS… : Debian, Ubuntu, Fedora, Arch, ancien NounoursOS) ;
  - un dossier : disque externe, sauvegarde, dossier personnel copié (Windows ou Linux).

Rien n'est jamais modifié sur la source. Rien n'est écrasé chez l'utilisateur : les fichiers
existants sont gardés, les profils d'applications récupérés sont ajoutés à côté des actuels.
Les applications sont retrouvées (menu Démarrer et registre de Windows, paquets, Flatpak et Snap
de Linux), puis installées depuis Debian ou Flathub, avec un équivalent quand il n'existe pas de
version Linux (Photoshop → GIMP…). N'importe pas Qt.
"""
import configparser
import glob
import json
import os
import re
import shutil
import subprocess
import time
import unicodedata

from . import migration as W   # disques Windows, montage, favoris, copie

MAISON = os.path.expanduser("~")
FS_LINUX = {"ext4", "ext3", "ext2", "btrfs", "xfs", "f2fs", "jfs", "reiserfs"}


def _norm(t):
    t = unicodedata.normalize("NFKD", t or "").encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9+#.]+", " ", t.lower())).strip()


# =====================================================================================
# Sources
# =====================================================================================
def _peripheriques_du_systeme():
    """Partitions utilisées par NounoursOS lui-même (à ne jamais proposer)."""
    res = set()
    for point in ("/", "/home", "/boot", "/boot/efi", "/run/live/medium"):
        try:
            src = subprocess.run(["findmnt", "-n", "-o", "SOURCE", point], capture_output=True, text=True,
                                 timeout=5).stdout.strip()
        except (OSError, subprocess.TimeoutExpired):
            continue
        if src:
            res.add(re.sub(r"\[.*\]$", "", src))      # Btrfs : /dev/sda2[/@] → /dev/sda2
    return res


def partitions():
    """Installations possibles sur les disques : [{chemin, nom, taille, fs, type, montage, chiffre}]."""
    try:
        out = subprocess.run(["lsblk", "-J", "-b", "-o", "NAME,PATH,FSTYPE,LABEL,UUID,SIZE,MOUNTPOINTS,MODEL"],
                             capture_output=True, text=True, timeout=10).stdout
        arbre = json.loads(out or "{}").get("blockdevices", [])
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return []
    a_exclure = _peripheriques_du_systeme()
    res = []

    def parcourir(noeuds, modele=""):
        for n in noeuds:
            fs = (n.get("fstype") or "").lower()
            chemin = n.get("path")
            modele_n = n.get("model") or modele
            montages = [m for m in (n.get("mountpoints") or []) if m]
            if chemin not in a_exclure and int(n.get("size") or 0) > 2 * 1024 ** 3:
                genre = ("windows" if fs in ("ntfs", "ntfs3", "bitlocker") else
                         "linux" if fs in FS_LINUX else
                         "chiffre" if fs == "crypto_luks" else None)
                if genre:
                    res.append({"chemin": chemin, "nom": n.get("label") or "", "taille": int(n.get("size") or 0),
                                "uuid": n.get("uuid") or "",
                                "fs": fs, "type": genre, "montage": montages[0] if montages else None,
                                "modele": (modele_n or "").strip(), "chiffre": fs in ("bitlocker", "crypto_luks")})
            parcourir(n.get("children") or [], modele_n)
    parcourir(arbre)
    return res


def ouvrir(partition):
    """Monte la partition en lecture seule et renvoie son point de montage."""
    if partition.get("montage"):
        return partition["montage"]
    return W.monter(partition["chemin"])


def fermer(partition):
    if partition.get("chemin") and not partition.get("montage"):
        W.demonter(partition["chemin"])


# =====================================================================================
# Analyse d'une racine : quel système, quels comptes
# =====================================================================================
def _os_release(racine):
    for sous in ("", "@", "root", "@rootfs", "@/.snapshots/1/snapshot"):
        f = os.path.join(racine, sous, "etc/os-release")
        try:
            with open(f, encoding="utf-8", errors="replace") as fh:
                d = dict(l.rstrip("\n").split("=", 1) for l in fh if "=" in l)
            return os.path.join(racine, sous).rstrip("/"), d.get("PRETTY_NAME", d.get("NAME", "Linux")).strip('"')
        except OSError:
            continue
    return None, None


def _est_maison_linux(d):
    return any(os.path.exists(os.path.join(d, x)) for x in (".config", ".bashrc", ".profile", ".local"))


def _est_profil_windows(d):
    return os.path.exists(os.path.join(d, "NTUSER.DAT")) or os.path.isdir(os.path.join(d, "AppData"))


def _ruche(fichier):
    """Ouvre une ruche du registre Windows (None si absente, abîmée ou hivex manquant)."""
    try:
        with open(fichier, "rb") as f:
            if f.read(4) != b"regf":
                return None
        import hivex
        return hivex.Hivex(fichier)
    except Exception:
        return None


def nom_windows(racine):
    """« Windows 11 Famille »… lu dans le registre si possible."""
    try:
        h = _ruche(os.path.join(racine, "Windows/System32/config/SOFTWARE"))
        n = _cle(h, ["Microsoft", "Windows NT", "CurrentVersion"])
        nom = _valeur(h, n, "ProductName") or "Windows"
        build = _valeur(h, n, "CurrentBuild") or "0"
        if nom.startswith("Windows 10") and build.isdigit() and int(build) >= 22000:
            nom = "Windows 11" + nom[len("Windows 10"):]   # Windows 11 se déclare encore « Windows 10 »
        return nom
    except Exception:
        return "Windows"


def analyser(racine):
    """Ce que contient une racine (partition montée ou dossier choisi).

    Renvoie une liste de profils : [{type, compte, base, systeme_racine, systeme}]
      base           : dossier personnel du compte (C:\\Users\\Paul, /home/paul)
      systeme_racine : racine du système (pour les applications), None si inconnue
    """
    racine = racine.rstrip("/") or "/"
    profils = []
    # Partition ou copie complète de Windows
    if os.path.isdir(os.path.join(racine, "Users")) and os.path.isdir(os.path.join(racine, "Windows")):
        nom = nom_windows(racine)
        for c in W.comptes(racine):
            profils.append({"type": "windows", "compte": c, "base": os.path.join(racine, "Users", c),
                            "systeme_racine": racine, "systeme": nom})
        return profils
    # Dossier « Users » seul ou un profil Windows
    if os.path.isdir(os.path.join(racine, "Users")):
        for c in W.comptes(racine):
            profils.append({"type": "windows", "compte": c, "base": os.path.join(racine, "Users", c),
                            "systeme_racine": None, "systeme": "Windows"})
        if profils:
            return profils
    if _est_profil_windows(racine):
        return [{"type": "windows", "compte": os.path.basename(racine), "base": racine, "systeme_racine": None,
                 "systeme": "Windows"}]
    # Linux : racine système, sous-volumes Btrfs, partition /home séparée, dossier personnel
    sysrac, nom = _os_release(racine)
    maisons = []
    for sous in ("home", "@home", "home/home"):
        d = os.path.join(racine, sous)
        if os.path.isdir(d):
            maisons.append(d)
    if sysrac and os.path.isdir(os.path.join(sysrac, "home")):
        maisons.append(os.path.join(sysrac, "home"))
    if not sysrac and not maisons:
        if _est_maison_linux(racine):
            return [{"type": "linux", "compte": os.path.basename(racine), "base": racine, "systeme_racine": None,
                     "systeme": "Linux"}]
        maisons.append(racine)                      # partition /home : un dossier par compte
    vus = set()
    for m in maisons:
        try:
            noms = sorted(os.listdir(m), key=str.lower)
        except OSError:
            continue
        for c in noms:
            d = os.path.join(m, c)
            if c in ("lost+found", "invite") or c.startswith(".") or not os.path.isdir(d) or not _est_maison_linux(d):
                continue
            cle = os.path.realpath(d)
            if cle in vus:
                continue
            vus.add(cle)
            profils.append({"type": "linux", "compte": c, "base": d, "systeme_racine": sysrac,
                            "systeme": nom or "Linux"})
    return profils


# =====================================================================================
# Fichiers personnels
# =====================================================================================
XDG = [("DOCUMENTS", "Documents"), ("PICTURES", "Images"), ("MUSIC", "Musique"), ("VIDEOS", "Vidéos"),
       ("DESKTOP", "Bureau"), ("DOWNLOAD", "Téléchargements"), ("TEMPLATES", "Modèles"), ("PUBLICSHARE", "Public")]


def _dossiers_linux(base):
    """Dossiers XDG de l'ancien compte (lus dans son user-dirs.dirs, sinon les noms habituels)."""
    lus = {}
    try:
        with open(os.path.join(base, ".config/user-dirs.dirs"), encoding="utf-8") as f:
            for l in f:
                m = re.match(r'XDG_(\w+)_DIR="(.*)"', l.strip())
                if m:
                    lus[m.group(1)] = m.group(2).replace("$HOME", base)
    except OSError:
        pass
    habituels = {"DOCUMENTS": ["Documents"], "PICTURES": ["Images", "Pictures"], "MUSIC": ["Musique", "Music"],
                 "VIDEOS": ["Vidéos", "Videos"], "DESKTOP": ["Bureau", "Desktop"],
                 "DOWNLOAD": ["Téléchargements", "Downloads"], "TEMPLATES": ["Modèles", "Templates"],
                 "PUBLICSHARE": ["Public"]}
    res = {}
    for cle, _fr in XDG:
        candidats = ([lus[cle]] if cle in lus else []) + [os.path.join(base, n) for n in habituels[cle]]
        for c in candidats:
            if os.path.isdir(c) and os.path.realpath(c) != os.path.realpath(base):
                res[cle] = c
                break
    return res


def fichiers(profil):
    """[{cle, titre, source, cible, taille, exacte}] : les dossiers personnels à copier."""
    res = []
    if profil["type"] == "windows":
        sources = {xdg: os.path.join(profil["base"], win) for win, xdg, _fr in W.DOSSIERS}
        onedrive = sorted(glob.glob(os.path.join(glob.escape(profil["base"]), "OneDrive*")))
    else:
        sources = _dossiers_linux(profil["base"])
        onedrive = []
    for cle, fr in XDG:
        src = sources.get(cle)
        if src and os.path.isdir(src):
            t, exacte = W.taille_dossier(src, limite_s=4)
            if t or os.listdir(src):
                res.append({"cle": "fichiers:" + cle, "titre": fr, "source": src,
                            "cible": W.dossier_xdg(cle, fr), "taille": t, "exacte": exacte})
    for od in onedrive:
        if os.path.isdir(od):
            t, exacte = W.taille_dossier(od, limite_s=4)
            res.append({"cle": "fichiers:onedrive", "titre": "OneDrive (fichiers présents sur le disque)",
                        "source": od, "cible": os.path.join(MAISON, "OneDrive"), "taille": t, "exacte": exacte})
            break
    return res


# =====================================================================================
# Réglages d'applications
# =====================================================================================
# cle, titre, résumé, chemins Windows (depuis le dossier du compte), chemins Linux, cible, coché par défaut,
# sous-dossiers seuls (None = tout), exclusions
REGLAGES = [
    ("firefox", "Firefox", "Favoris, historique, extensions, mots de passe enregistrés",
     ["AppData/Roaming/Mozilla/Firefox"],
     [".mozilla/firefox", "snap/firefox/common/.mozilla/firefox", ".var/app/org.mozilla.firefox/.mozilla/firefox"],
     ".mozilla/firefox", True, None, ["cache2", "startupCache", "crashes", "minidumps", "Crash Reports"]),
    ("thunderbird", "Thunderbird", "Comptes de courriel, messages et carnet d'adresses",
     ["AppData/Roaming/Thunderbird"],
     [".thunderbird", "snap/thunderbird/common/.thunderbird", ".var/app/org.mozilla.Thunderbird/.thunderbird"],
     ".thunderbird", True, None, ["cache2", "startupCache", "crashes"]),
    ("chrome", "Google Chrome", "Favoris, historique et extensions (pas les mots de passe de Windows)",
     ["AppData/Local/Google/Chrome/User Data"], [".config/google-chrome"], ".config/google-chrome", True, None,
     ["Cache", "Code Cache", "GPUCache", "Service Worker", "ShaderCache", "GrShaderCache", "Crashpad"]),
    ("chromium", "Chromium", "Favoris, historique et extensions",
     ["AppData/Local/Chromium/User Data"], [".config/chromium", "snap/chromium/common/chromium"],
     ".config/chromium", True, None, ["Cache", "Code Cache", "GPUCache", "Service Worker", "ShaderCache"]),
    ("obs", "OBS Studio", "Scènes, sources, profils de diffusion (Twitch, YouTube, Kick)",
     ["AppData/Roaming/obs-studio"], [".config/obs-studio", ".var/app/com.obsproject.Studio/config/obs-studio"],
     ".var/app/com.obsproject.Studio/config/obs-studio", True, None, ["logs", "crashes", "updates", "profiler_data"]),
    ("minecraft", "Minecraft", "Mondes, packs de ressources, captures et serveurs enregistrés",
     ["AppData/Roaming/.minecraft"], [".minecraft", ".var/app/com.mojang.Minecraft/.minecraft"], ".minecraft",
     True, ["saves", "resourcepacks", "shaderpacks", "screenshots", "options.txt", "servers.dat"], []),
    ("vscode", "Visual Studio Code", "Réglages, raccourcis et extraits de code",
     ["AppData/Roaming/Code/User"], [".config/Code/User", ".var/app/com.visualstudio.code/config/Code/User"],
     ".config/Code/User", True, ["settings.json", "keybindings.json", "snippets"], []),
    ("polices", "Polices installées", "Les polices ajoutées à la main",
     ["AppData/Local/Microsoft/Windows/Fonts"], [".local/share/fonts", ".fonts"], ".local/share/fonts", True,
     None, []),
    ("steam", "Jeux Steam installés", "Évite de tout retélécharger : Steam vérifie les jeux au démarrage",
     ["@systeme/Program Files (x86)/Steam/steamapps"],
     [".local/share/Steam/steamapps", ".steam/steam/steamapps",
      ".var/app/com.valvesoftware.Steam/.local/share/Steam/steamapps"],
     ".local/share/Steam/steamapps", False, ["common", "appmanifest_*.acf"], ["shadercache", "downloading", "temp"]),
    ("ssh", "Clés SSH", "Pour se connecter à ses serveurs et à GitHub sans mot de passe",
     [".ssh"], [".ssh"], ".ssh", False, None, []),
    ("gnupg", "Clés GPG", "Signature et chiffrement", [], [".gnupg"], ".gnupg", False, None,
     ["S.*", "*.lock", "random_seed"]),
]


def _premier(base, systeme_racine, chemins):
    for c in chemins:
        if c.startswith("@systeme/"):
            if not systeme_racine:
                continue
            p = os.path.join(systeme_racine, c[len("@systeme/"):])
        else:
            p = os.path.join(base, c)
        if os.path.exists(p) and (not os.path.isdir(p) or os.listdir(p)):
            return p
    return None


def _taille_selection(source, seulement):
    if not seulement:
        return W.taille_dossier(source, limite_s=3)
    total, exacte = 0, True
    for motif in seulement:
        for p in glob.glob(os.path.join(glob.escape(source), motif)):
            if os.path.isdir(p):
                t, e = W.taille_dossier(p, limite_s=3)
                total, exacte = total + t, exacte and e
            elif os.path.isfile(p):
                total += os.path.getsize(p)
    return total, exacte


def reglages(profil):
    """[{cle, titre, resume, source, cible, taille, defaut, seulement, exclure}]"""
    res = []
    for cle, titre, resume, win, lin, cible, defaut, seulement, exclure in REGLAGES:
        src = _premier(profil["base"], profil.get("systeme_racine"), win if profil["type"] == "windows" else lin)
        if not src:
            continue
        t, exacte = _taille_selection(src, seulement)
        if cle == "steam" and t < 50 * 1024 ** 2:
            continue                                  # Steam installé mais sans jeu
        res.append({"cle": "reglages:" + cle, "titre": titre, "resume": resume, "source": src,
                    "cible": os.path.join(MAISON, cible), "taille": t, "exacte": exacte, "defaut": defaut,
                    "seulement": seulement, "exclure": exclure, "type": profil["type"]})
    fond = fond_ecran(profil)
    if fond:
        res.append({"cle": "reglages:fond", "titre": "Fond d'écran", "resume": "L'image du bureau de l'ancien système",
                    "source": fond, "cible": os.path.join(W.dossier_xdg("PICTURES", "Images"),
                                                          "Fond d'écran récupéré" + _extension(fond)),
                    "taille": os.path.getsize(fond), "exacte": True, "defaut": True})
    if profil["type"] == "windows":
        fav = W.favoris(None, profil["compte"], profil=profil["base"])
        if fav:
            res.append({"cle": "reglages:favoris", "titre": f"Favoris d'Edge, Chrome et Firefox ({len(fav)})",
                        "resume": "Rassemblés dans un fichier à importer dans n'importe quel navigateur",
                        "source": None, "favoris": fav, "taille": 0, "exacte": True, "defaut": True,
                        "cible": os.path.join(W.dossier_xdg("DOCUMENTS", "Documents"),
                                              f"Favoris de {profil['systeme']}.html")})
    return res


def _extension(chemin):
    e = os.path.splitext(chemin)[1].lower()
    if e in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
        return e
    try:
        with open(chemin, "rb") as f:
            debut = f.read(8)
        return ".png" if debut.startswith(b"\x89PNG") else ".jpg"
    except OSError:
        return ".jpg"


def fond_ecran(profil):
    base = profil["base"]
    if profil["type"] == "windows":
        f = os.path.join(base, "AppData/Roaming/Microsoft/Windows/Themes/TranscodedWallpaper")
        return f if os.path.isfile(f) and os.path.getsize(f) > 10000 else None
    # KDE Plasma
    try:
        with open(os.path.join(base, ".config/plasma-org.kde.plasma.desktop-appletsrc"), encoding="utf-8") as f:
            for l in f:
                if l.startswith("Image="):
                    p = l.split("=", 1)[1].strip().replace("file://", "")
                    p = p.replace("/home/" + profil["compte"], base) if p.startswith("/home/") else p
                    if p.startswith("/usr/") and profil.get("systeme_racine"):
                        p = os.path.join(profil["systeme_racine"], p.lstrip("/"))
                    if os.path.isfile(p):
                        return p
    except OSError:
        pass
    return None


# =====================================================================================
# Applications
# =====================================================================================
# Cibles : (nom affiché, "apt:<paquet>" ou "fp:<id Flathub>")
C = {
    "chrome": ("Google Chrome", "fp:com.google.Chrome"), "edge": ("Microsoft Edge", "fp:com.microsoft.Edge"),
    "chromium": ("Chromium", "apt:chromium"), "firefox": ("Firefox", "apt:firefox-esr"),
    "brave": ("Brave", "fp:com.brave.Browser"), "opera": ("Opera", "fp:com.opera.Opera"),
    "vivaldi": ("Vivaldi", "fp:com.vivaldi.Vivaldi"), "thunderbird": ("Thunderbird", "apt:thunderbird"),
    "discord": ("Discord", "fp:com.discordapp.Discord"), "teams": ("Teams pour Linux", "fp:com.github.IsmaelMartinez.teams_for_linux"),
    "zoom": ("Zoom", "fp:us.zoom.Zoom"), "slack": ("Slack", "fp:com.slack.Slack"),
    "telegram": ("Telegram", "fp:org.telegram.desktop"), "signal": ("Signal", "fp:org.signal.Signal"),
    "element": ("Element", "fp:im.riot.Riot"), "whatsapp": ("ZapZap (WhatsApp)", "fp:com.rtosta.zapzap"),
    "vlc": ("VLC", "apt:vlc"), "spotify": ("Spotify", "fp:com.spotify.Client"),
    "audacity": ("Audacity", "apt:audacity"), "strawberry": ("Strawberry", "apt:strawberry"),
    "mpv": ("mpv", "apt:mpv"), "obs": ("OBS Studio", "fp:com.obsproject.Studio"), "gimp": ("GIMP", "apt:gimp"),
    "krita": ("Krita", "apt:krita"), "inkscape": ("Inkscape", "apt:inkscape"), "kdenlive": ("Kdenlive", "apt:kdenlive"),
    "blender": ("Blender", "apt:blender"), "pinta": ("Pinta", "fp:com.github.PintaProject.Pinta"),
    "darktable": ("darktable", "apt:darktable"), "lmms": ("LMMS", "apt:lmms"), "handbrake": ("HandBrake", "fp:fr.handbrake.ghb"),
    "shotcut": ("Shotcut", "fp:org.shotcut.Shotcut"), "davinci": ("Kdenlive", "apt:kdenlive"),
    "libreoffice": ("LibreOffice", "apt:libreoffice"), "onlyoffice": ("ONLYOFFICE", "fp:org.onlyoffice.desktopeditors"),
    "obsidian": ("Obsidian", "fp:md.obsidian.Obsidian"), "okular": ("Okular", "apt:okular"),
    "calibre": ("Calibre", "apt:calibre"), "xournal": ("Xournal++", "apt:xournalpp"),
    "vscode": ("Visual Studio Code", "fp:com.visualstudio.code"), "rider": ("JetBrains Rider", "fp:com.jetbrains.Rider"),
    "intellij": ("IntelliJ IDEA Community", "fp:com.jetbrains.IntelliJ-IDEA-Community"),
    "pycharm": ("PyCharm Community", "fp:com.jetbrains.PyCharm-Community"),
    "androidstudio": ("Android Studio", "fp:com.google.AndroidStudio"), "kate": ("Kate", "apt:kate"),
    "git": ("Git", "apt:git"), "githubdesktop": ("GitHub Desktop", "fp:io.github.shiftey.Desktop"),
    "postman": ("Postman", "fp:com.getpostman.Postman"), "filezilla": ("FileZilla", "apt:filezilla"),
    "putty": ("PuTTY", "apt:putty"), "dbeaver": ("DBeaver", "fp:io.dbeaver.DBeaverCommunity"),
    "nodejs": ("Node.js", "apt:nodejs"), "jdk": ("Java (OpenJDK)", "apt:default-jdk"),
    "godot": ("Godot", "fp:org.godotengine.Godot"), "unity": ("Unity Hub", "fp:com.unity.UnityHub"),
    "docker": ("Docker", "apt:docker.io"), "boxes": ("Boxes (machines virtuelles)", "fp:org.gnome.Boxes"),
    "virtmanager": ("Gestionnaire de machines virtuelles", "apt:virt-manager"),
    "steam": ("Steam", "fp:com.valvesoftware.Steam"), "heroic": ("Heroic (Epic Games, GOG, Amazon)", "fp:com.heroicgameslauncher.hgl"),
    "lutris": ("Lutris", "fp:net.lutris.Lutris"), "prism": ("Prism Launcher (Minecraft)", "fp:org.prismlauncher.PrismLauncher"),
    "minecraft": ("Minecraft Launcher", "fp:com.mojang.Minecraft"),
    "retroarch": ("RetroArch", "apt:retroarch"), "dolphinemu": ("Dolphin (émulateur)", "fp:org.DolphinEmu.dolphin-emu"),
    "parsec": ("Parsec", "fp:com.parsecgaming.parsec"), "moonlight": ("Moonlight", "fp:com.moonlight_stream.Moonlight"),
    "qbittorrent": ("qBittorrent", "apt:qbittorrent"), "rustdesk": ("RustDesk", "fp:com.rustdesk.RustDesk"),
    "keepassxc": ("KeePassXC", "apt:keepassxc"), "bitwarden": ("Bitwarden", "fp:com.bitwarden.desktop"),
    "flameshot": ("Flameshot", "apt:flameshot"), "impression": ("Impression (créer une clé USB)", "fp:io.gitlab.adhami3310.Impression"),
    "mkvtoolnix": ("MKVToolNix", "apt:mkvtoolnix-gui"), "wireshark": ("Wireshark", "apt:wireshark"),
    "nextcloud": ("Nextcloud", "apt:nextcloud-desktop"), "dropbox": ("Dropbox", "fp:com.dropbox.Client"),
    "protonvpn": ("Proton VPN", "fp:com.protonvpn.www"), "piper": ("Piper (souris de jeu)", "apt:piper"),
    "openrgb": ("OpenRGB", "fp:org.openrgb.OpenRGB"), "streamcontroller": ("StreamController (Stream Deck)", "fp:com.core447.StreamController"),
    "easyeffects": ("Easy Effects", "fp:com.github.wwmm.easyeffects"), "chatterino": ("Chatterino", "fp:com.chatterino.chatterino"),
    "anki": ("Anki", "fp:net.ankiweb.Anki"), "localsend": ("LocalSend", "fp:org.localsend.localsend_app"),
    "freecad": ("FreeCAD", "apt:freecad"), "kicad": ("KiCad", "apt:kicad"), "arduino": ("Arduino IDE", "fp:cc.arduino.IDE2"),
    "cura": ("UltiMaker Cura", "fp:com.ultimaker.cura"), "audiorelay": ("Easy Effects", "fp:com.github.wwmm.easyeffects"),
}

# Logiciels Windows : (motif sur le nom normalisé, cible, équivalent ?)
WINDOWS = [
    (r"^google chrome\b", "chrome", False), (r"^microsoft edge\b", "edge", False), (r"^mozilla firefox|^firefox\b", "firefox", False),
    (r"^brave\b", "brave", False), (r"^opera( gx)?\b", "opera", False), (r"^vivaldi\b", "vivaldi", False),
    (r"thunderbird", "thunderbird", False), (r"^outlook\b|microsoft outlook", "thunderbird", True),
    (r"^discord\b", "discord", False), (r"microsoft teams|^teams\b", "teams", True), (r"^zoom\b", "zoom", False),
    (r"^slack\b", "slack", False), (r"^telegram", "telegram", False), (r"^signal\b", "signal", False),
    (r"^element\b", "element", False), (r"^whatsapp\b", "whatsapp", True),
    (r"^vlc\b|vlc media player", "vlc", False), (r"^spotify\b", "spotify", False), (r"^audacity\b", "audacity", False),
    (r"^itunes\b|foobar2000|^musicbee\b|^aimp\b|^winamp\b", "strawberry", True),
    (r"potplayer|mpc hc|mpc be|media player classic|k lite", "mpv", True),
    (r"^obs studio\b|^obs\b|streamlabs|twitch studio", "obs", False),
    (r"photoshop|paintshop|affinity photo", "gimp", True), (r"^gimp\b", "gimp", False), (r"^krita\b", "krita", False),
    (r"illustrator|coreldraw|affinity designer", "inkscape", True), (r"^inkscape\b", "inkscape", False),
    (r"premiere|vegas pro|^clipchamp|filmora|^capcut|camtasia", "kdenlive", True),
    (r"davinci resolve", "davinci", True), (r"^kdenlive\b", "kdenlive", False), (r"^shotcut\b", "shotcut", False),
    (r"^blender\b", "blender", False), (r"paint\.net|paint net", "pinta", True), (r"lightroom", "darktable", True),
    (r"fl studio|ableton", "lmms", True), (r"^handbrake\b", "handbrake", False),
    (r"microsoft (office|365|word|excel|powerpoint)|^word$|^excel$|^powerpoint$|^office\b|^wps office", "libreoffice", True),
    (r"^libreoffice\b", "libreoffice", False), (r"^onlyoffice\b", "onlyoffice", False), (r"^obsidian\b", "obsidian", False),
    (r"acrobat|foxit|pdf x change|sumatra", "okular", True), (r"^calibre\b", "calibre", False),
    (r"onenote", "xournal", True),
    (r"visual studio code|^vs ?code\b", "vscode", False), (r"^visual studio( 20\d\d)?\b|^rider\b|jetbrains rider", "rider", True),
    (r"intellij", "intellij", False), (r"pycharm", "pycharm", False), (r"android studio", "androidstudio", False),
    (r"notepad\+\+|sublime text|notepad 2|^notepads\b", "kate", True),
    (r"^git( for windows| bash|$)", "git", False), (r"github desktop", "githubdesktop", False),
    (r"^postman\b", "postman", False), (r"^filezilla\b|^winscp\b|cyberduck", "filezilla", False),
    (r"^putty\b|mobaxterm", "putty", False), (r"heidisql|mysql workbench|^dbeaver\b|ssms|sql server management", "dbeaver", True),
    (r"^node\.?js\b", "nodejs", False), (r"^java\b|jdk|openjdk|temurin|zulu", "jdk", False),
    (r"^godot\b", "godot", False), (r"unity hub|^unity\b", "unity", False), (r"docker desktop", "docker", True),
    (r"virtualbox|vmware", "virtmanager", True),
    (r"^steam$|^steam\b", "steam", False), (r"epic games|^gog galaxy", "heroic", True),
    (r"^ea app$|^ea$|^origin\b|ubisoft connect|^uplay\b|battle\.?net|rockstar games launcher|amazon games", "lutris", True),
    (r"minecraft", "minecraft", False), (r"^retroarch\b", "retroarch", False), (r"^dolphin\b", "dolphinemu", False),
    (r"^parsec\b", "parsec", False), (r"^moonlight\b|geforce now", "moonlight", True),
    (r"qbittorrent|utorrent|bittorrent|vuze", "qbittorrent", True),
    (r"teamviewer|anydesk|^rustdesk\b", "rustdesk", True), (r"keepass", "keepassxc", True),
    (r"^bitwarden\b", "bitwarden", False), (r"sharex|greenshot|lightshot|snagit", "flameshot", True),
    (r"^rufus\b|balena ?etcher|win32 ?disk ?imager", "impression", True), (r"mkvtoolnix", "mkvtoolnix", False),
    (r"^wireshark\b", "wireshark", False), (r"^nextcloud\b", "nextcloud", False), (r"^dropbox\b", "dropbox", False),
    (r"proton ?vpn", "protonvpn", False), (r"logitech g ?hub|razer synapse|steelseries", "piper", True),
    (r"icue|signalrgb|aura sync|mystic light", "openrgb", True), (r"stream ?deck", "streamcontroller", True),
    (r"voicemeeter|nvidia broadcast|equalizer ?apo", "easyeffects", True), (r"chatterino", "chatterino", False),
    (r"^anki\b", "anki", False), (r"^localsend\b", "localsend", False), (r"^freecad\b", "freecad", False),
    (r"^kicad\b", "kicad", False), (r"^arduino\b", "arduino", False), (r"ultimaker cura|^cura\b", "cura", False),
]

# Snap → cible (les snaps n'existent pas sur NounoursOS)
SNAPS = {"firefox": "firefox", "thunderbird": "thunderbird", "chromium": "chromium", "discord": "discord",
         "spotify": "spotify", "code": "vscode", "vlc": "vlc", "obs-studio": "obs", "telegram-desktop": "telegram",
         "slack": "slack", "zoom-client": "zoom", "signal-desktop": "signal", "gimp": "gimp", "inkscape": "inkscape",
         "krita": "krita", "kdenlive": "kdenlive", "blender": "blender", "audacity": "audacity",
         "libreoffice": "libreoffice", "onlyoffice-desktopeditors": "onlyoffice", "postman": "postman",
         "intellij-idea-community": "intellij", "pycharm-community": "pycharm", "android-studio": "androidstudio",
         "teams-for-linux": "teams", "brave": "brave", "opera": "opera", "steam": "steam", "obsidian": "obsidian",
         "bitwarden": "bitwarden", "keepassxc": "keepassxc", "qbittorrent-arnatious": "qbittorrent",
         "filezilla": "filezilla", "dbeaver-ce": "dbeaver", "godot-4": "godot", "rustdesk": "rustdesk",
         "localsend": "localsend", "flameshot": "flameshot", "anki-desktop": "anki", "prismlauncher": "prism",
         "whatsapp-for-linux": "whatsapp", "element-desktop": "element", "freecad": "freecad", "kicad": "kicad",
         "arduino": "arduino", "mpv": "mpv", "calibre": "calibre", "nextcloud-desktop-client": "nextcloud",
         "heroic": "heroic", "lutris": "lutris", "retroarch": "retroarch", "darktable": "darktable"}

# Ce qui fait partie de l'ancien système, pas un choix de l'utilisateur
IGNORER_WINDOWS = re.compile(
    r"(uninstall|desinstall|readme|lisez moi|\bhelp\b|\baide\b|documentation|release notes|website|site web|"
    r"^microsoft (visual c\+\+|\.net|update|edge update|edge webview)|redistributable|runtime|^windows |"
    r"^microsoft store|^xbox|^onedrive|^cortana|^copilot|driver|pilote|^intel|^nvidia|^amd |^realtek|^dell |"
    r"^hp |^lenovo|^asus|^acer|^msi |^sdk|tools for|command prompt|powershell|^outil|^accessibilit|"
    r"^paint$|^notepad$|^bloc notes|^calculat|^snipping|^capture|^wordpad|^magnifier|^loupe|"
    r"^steamworks|^vcredist|^directx|^bonjour|^java update|^google update|installer$|updater$)")
IGNORER_LINUX = re.compile(
    r"^(org\.gnome\.(nautilus|settings|control|terminal|tweaks|software|baobab|disk|logs|system|font|characters|"
    r"extensions|shell|evince|calculator|texteditor|gedit|eog|loupe|totem|yelp|screenshot|seahorse|clocks|"
    r"weather|maps|contacts|calendar|snapshot|console|connections|ptyxis|tecla)|gnome-|nautilus|yelp|"
    r"org\.kde\.(dolphin|konsole|systemsettings|plasma|kinfocenter|discover|spectacle|ark|kwrite|kcalc|kmenuedit|"
    r"khelpcenter|partitionmanager|kwalletmanager|ksysguard|plasma-systemmonitor|gwenview|okular|kate|elisa|"
    r"dragonplayer|haruna|krunner|kdeconnect)|xfce|thunar|mate-|caja|cinnamon|nemo|lxqt|pcmanfm|"
    r"software-properties|update-manager|ubuntu|apport|snap-store|firmware|nm-|nvidia-settings|"
    r"debian-|xterm|uxterm|im-config|org\.freedesktop|ibus|fcitx|vim|htop|info|display-im6|gparted|"
    r"synaptic|gdebi|pavucontrol|blueman|system-config|org\.fedoraproject|fedora|anaconda|manjaro|pamac|"
    r"mintinstall|mint|timeshift|calamares|install-debian|winboat|nounours)",
    re.I)


# Identifiants winget (Windows) : pour réinstaller la version Windows dans WinBoat
WINGET = [
    (r"photoshop", "Adobe.CreativeCloud"), (r"illustrator|premiere|after effects|lightroom|adobe creative",
                                             "Adobe.CreativeCloud"),
    (r"acrobat reader|adobe acrobat", "Adobe.Acrobat.Reader.64-bit"),
    (r"microsoft (office|365)|^word$|^excel$|^powerpoint$|^outlook$|^onenote$|^access$|^publisher$",
     "Microsoft.Office"),
    (r"^visual studio code|^vs ?code", "Microsoft.VisualStudioCode"),
    (r"^visual studio( 20\d\d)?( community)?\b", "Microsoft.VisualStudio.2022.Community"),
    (r"\.net( desktop)? (sdk|runtime)|^microsoft \.net sdk", "Microsoft.DotNet.SDK.8"),
    (r"notepad\+\+", "Notepad++.Notepad++"), (r"paint\.net|paint net", "dotPDN.PaintDotNet"),
    (r"^7-?zip", "7zip.7zip"), (r"^winrar", "RARLab.WinRAR"), (r"^itunes", "Apple.iTunes"),
    (r"foobar2000", "PeterPawlowski.foobar2000"), (r"musicbee", "MusicBee.MusicBee"), (r"potplayer", "Daum.PotPlayer"),
    (r"k lite", "CodecGuide.K-LiteCodecPack.Standard"), (r"microsoft teams|^teams\b", "Microsoft.Teams"),
    (r"heidisql", "HeidiSQL.HeidiSQL"), (r"mysql workbench", "Oracle.MySQLWorkbench"),
    (r"sql server management|ssms", "Microsoft.SQLServerManagementStudio"), (r"^winscp", "WinSCP.WinSCP"),
    (r"mobaxterm", "Mobatek.MobaXterm"), (r"^putty", "PuTTY.PuTTY"), (r"teamviewer", "TeamViewer.TeamViewer"),
    (r"anydesk", "AnyDesk.AnyDesk"), (r"sharex", "ShareX.ShareX"), (r"greenshot", "Greenshot.Greenshot"),
    (r"^rufus", "Rufus.Rufus"), (r"etcher", "Balena.Etcher"), (r"voicemeeter", "VB-Audio.Voicemeeter"),
    (r"logitech g ?hub", "Logitech.GHUB"), (r"icue", "Corsair.iCUE.5"), (r"stream ?deck", "Elgato.StreamDeck"),
    (r"streamlabs", "Streamlabs.Streamlabs"), (r"^ea app$|^ea$|ea desktop", "ElectronicArts.EADesktop"),
    (r"ubisoft connect|^uplay", "Ubisoft.Connect"), (r"battle\.?net", "Blizzard.BattleNet"),
    (r"epic games", "EpicGames.EpicGamesLauncher"), (r"gog galaxy", "GOG.Galaxy"), (r"^discord", "Discord.Discord"),
    (r"^spotify", "Spotify.Spotify"), (r"^google chrome", "Google.Chrome"), (r"firefox", "Mozilla.Firefox"),
    (r"^vlc|vlc media player", "VideoLAN.VLC"), (r"^obs studio|^obs\b", "OBSProject.OBSStudio"),
    (r"^git( for windows| bash|$)", "Git.Git"), (r"github desktop", "GitHub.GitHubDesktop"), (r"^steam$", "Valve.Steam"),
    (r"^zoom", "Zoom.Zoom"), (r"^slack", "SlackTechnologies.Slack"), (r"^telegram", "Telegram.TelegramDesktop"),
    (r"^audacity", "Audacity.Audacity"), (r"^gimp", "GIMP.GIMP"), (r"^krita", "KDE.Krita"),
    (r"^inkscape", "Inkscape.Inkscape"), (r"^blender", "BlenderFoundation.Blender"), (r"handbrake", "HandBrake.HandBrake"),
    (r"^libreoffice", "TheDocumentFoundation.LibreOffice"), (r"capcut", "ByteDance.CapCut"),
    (r"camtasia", "TechSmith.Camtasia"), (r"fl studio", "ImageLine.FLStudio"), (r"unity hub", "Unity.UnityHub"),
    (r"^godot", "GodotEngine.GodotEngine"), (r"^node\.?js", "OpenJS.NodeJS.LTS"),
    (r"temurin|openjdk|^java\b", "EclipseAdoptium.Temurin.21.JDK"), (r"^python 3", "Python.Python.3.12"),
    (r"jetbrains rider|^rider\b", "JetBrains.Rider"), (r"intellij", "JetBrains.IntelliJIDEA.Community"),
    (r"pycharm", "JetBrains.PyCharm.Community"), (r"android studio", "Google.AndroidStudio"),
    (r"^postman", "Postman.Postman"), (r"filezilla", "TimKosse.FileZilla.Client"),
    (r"wireshark", "WiresharkFoundation.Wireshark"), (r"qbittorrent", "qBittorrent.qBittorrent"),
    (r"^keepass\b|keepass 2", "DominikReichl.KeePass"), (r"bitwarden", "Bitwarden.Bitwarden"),
    (r"^dropbox", "Dropbox.Dropbox"), (r"^nextcloud", "Nextcloud.NextcloudDesktop"), (r"proton ?vpn", "Proton.ProtonVPN"),
    (r"^parsec", "Parsec.Parsec"), (r"^brave", "Brave.Brave"), (r"^opera gx", "Opera.OperaGX"), (r"^opera\b", "Opera.Opera"),
    (r"^vivaldi", "Vivaldi.Vivaldi"), (r"^notion\b", "Notion.Notion"), (r"^obsidian", "Obsidian.Obsidian"),
    (r"^calibre", "calibre.calibre"), (r"mkvtoolnix", "MoritzBunkus.MKVToolNix"), (r"^arduino", "ArduinoSA.IDE.stable"),
    (r"ultimaker cura|^cura\b", "UltiMaker.Cura"), (r"^freecad", "FreeCAD.FreeCAD"), (r"^kicad", "KiCad.KiCad"),
    (r"^anki\b", "Anki.Anki"), (r"minecraft launcher|^minecraft$", "Mojang.MinecraftLauncher"),
    (r"^signal\b", "OpenWhisperSystems.Signal"), (r"^element\b", "Element.Element"),
]
# Ce qui ne sert à rien dans WinBoat (déjà fourni par Windows, ou qui demande un vrai PC)
# Jeux (une machine virtuelle sans carte graphique les ferait ramer : Heroic ou Lutris s'en chargent sous
# Linux) et outils de matériel (le périphérique est branché côté Linux) : l'équivalent Linux est le bon choix.
PAS_DANS_WINBOAT = re.compile(r"(^microsoft edge|virtualbox|vmware|docker desktop|hyper-v|wsl|geforce|"
                              r"msi afterburner|cpu-z|gpu-z|hwmonitor|crystaldisk|ccleaner|everything$|"
                              r"minecraft|epic games|gog galaxy|^ea app$|^ea$|ubisoft|uplay|battle\.?net|rockstar|"
                              r"amazon games|stream ?deck|g ?hub|icue|razer|steelseries|voicemeeter|signalrgb|"
                              r"aura sync|mystic light|nvidia broadcast)")


def utile_dans_winboat(a):
    """Proposer cette application dans WinBoat ? Pas quand elle existe vraiment sous Linux."""
    if a.get("winboat_doublon"):
        return False
    if a["winboat_defaut"]:
        return True
    lin = a.get("linux")
    native = (lin is not None and not lin["equivalent"]) or (a.get("deja_linux") and not lin)
    return not native and not PAS_DANS_WINBOAT.search(_norm(a["nom"]))


def _winget(n):
    for motif, ident in WINGET:
        if re.search(motif, n):
            return ident
    return None


def applis_windows(profil, deja=None):
    """Chaque application de l'ancien Windows, avec ses deux possibilités :

    [{nom, linux: cible|None, winget: id|None, linux_defaut, winboat_defaut}]
      linux   : version Linux (ou équivalent) à installer ici, None si déjà présente ou inconnue
      winget  : identifiant pour la réinstaller dans WinBoat (None : recherche par le nom)
    Par défaut : une application qui existe vraiment sous Linux s'installe sous Linux ; une
    application sans version Linux (Photoshop, Office, Visual Studio…) va dans WinBoat.
    """
    debs, fps = deja if deja is not None else _installes()
    registre = set(_norm(n) for n in _registre_windows(profil))
    res, vus = [], set()
    for nom in _registre_windows(profil) + _menu_demarrer(profil):
        n = _norm(nom)
        if not n or n in vus or IGNORER_WINDOWS.search(n):
            continue
        vus.add(n)
        cible = None
        for motif, cle, equiv in WINDOWS:
            if re.search(motif, n):
                cible = _cible(cle, nom, equiv)
                break
        winget = _winget(n)
        if cible is None and winget is None and n not in registre:
            continue                              # simple raccourci inconnu : sans doute pas une application
        deja_la = cible and ((cible.get("apt") in debs) or (cible.get("flatpak") in fps))
        pas_winboat = bool(PAS_DANS_WINBOAT.search(n))
        # Version Linux : l'application elle-même, ou l'équivalent quand WinBoat n'est pas adapté
        native = cible is not None and (not cible["equivalent"] or pas_winboat)
        res.append({"nom": nom, "linux": None if deja_la else cible, "winget": winget,
                    "deja_linux": bool(deja_la),
                    "linux_defaut": bool(cible and native and not deja_la),
                    "winboat_defaut": (not native) and not pas_winboat
                    and (winget is not None or n in registre)})
    # Une même cible Linux (Word et Excel → LibreOffice) n'est proposée qu'une fois
    pris = set()
    for a in res:
        ref = a["linux"] and (a["linux"].get("apt") or a["linux"].get("flatpak"))
        if ref in pris:
            a["linux"], a["linux_defaut"] = None, False
        elif ref:
            pris.add(ref)
    # Une même application winget (Word, Excel → Office) n'est installée qu'une fois
    pris = set()
    for a in res:
        if a["winget"] and a["winget"] in pris:
            a["winboat_doublon"] = True
        elif a["winget"]:
            pris.add(a["winget"])
    return res


def _cle(h, chemin):
    n = h.root()
    for p in chemin:
        n = h.node_get_child(n, p)
        if not n:
            return None
    return n


def _valeur(h, noeud, nom):
    try:
        v = h.node_get_value(noeud, nom)
        t, _ = h.value_type(v)
        if t in (1, 2):                       # REG_SZ / REG_EXPAND_SZ
            return h.value_string(v).strip()
        if t == 4:
            return str(h.value_dword(v))
    except Exception:
        return None
    return None


def _registre_windows(profil):
    """Noms des programmes installés (registre), si python3-hivex est présent."""
    noms = []
    ruches = []
    if profil.get("systeme_racine"):
        ruches.append((os.path.join(profil["systeme_racine"], "Windows/System32/config/SOFTWARE"),
                       [["Microsoft", "Windows", "CurrentVersion", "Uninstall"],
                        ["WOW6432Node", "Microsoft", "Windows", "CurrentVersion", "Uninstall"]]))
    ruches.append((os.path.join(profil["base"], "NTUSER.DAT"),
                   [["Software", "Microsoft", "Windows", "CurrentVersion", "Uninstall"]]))
    for fichier, chemins in ruches:
        h = _ruche(fichier)
        if h is None:
            continue
        for chemin in chemins:
            try:
                n = _cle(h, chemin)
                for enfant in (h.node_children(n) if n else []):
                    nom = _valeur(h, enfant, "DisplayName")
                    if not nom or _valeur(h, enfant, "SystemComponent") == "1" or _valeur(h, enfant, "ParentKeyName"):
                        continue
                    if (_valeur(h, enfant, "ReleaseType") or "") in ("Update", "Hotfix", "Security Update"):
                        continue
                    noms.append(nom)
            except Exception:
                continue
    return noms


def _menu_demarrer(profil):
    noms = []
    dossiers = [os.path.join(profil["base"], "AppData/Roaming/Microsoft/Windows/Start Menu/Programs")]
    if profil.get("systeme_racine"):
        dossiers.append(os.path.join(profil["systeme_racine"], "ProgramData/Microsoft/Windows/Start Menu/Programs"))
    for d in dossiers:
        for racine, _ds, fs in os.walk(d):
            noms += [os.path.splitext(f)[0] for f in fs if f.lower().endswith((".lnk", ".url"))]
    # Applications installées pour l'utilisateur seul (Discord, Spotify…)
    for d in ("AppData/Local", "AppData/Local/Programs", "AppData/Roaming"):
        try:
            noms += [n for n in os.listdir(os.path.join(profil["base"], d))
                     if n.lower() in ("discord", "spotify", "obsidian", "slack", "zoom", "telegram desktop",
                                      "github desktop", "postman", "signal", "programs")
                     and n.lower() != "programs"]
        except OSError:
            pass
    return noms


def _desktop_linux(fichier):
    """(nom, cacher) d'un fichier .desktop."""
    c = configparser.ConfigParser(interpolation=None, strict=False)
    try:
        c.read(fichier, encoding="utf-8")
        e = c["Desktop Entry"]
    except (configparser.Error, KeyError, OSError, UnicodeDecodeError):
        return None, True
    cacher = e.get("NoDisplay", "false").lower() == "true" or e.get("Type", "Application") != "Application" \
        or e.get("Hidden", "false").lower() == "true"
    return e.get("Name[fr]") or e.get("Name"), cacher


def _paquets_manuels(sysrac):
    """Paquets Debian/Ubuntu installés par l'utilisateur (pas en dépendance)."""
    auto, installes = set(), set()
    try:
        with open(os.path.join(sysrac, "var/lib/apt/extended_states"), encoding="utf-8") as f:
            nom = None
            for l in f:
                if l.startswith("Package:"):
                    nom = l.split(":", 1)[1].strip()
                elif l.startswith("Auto-Installed: 1") and nom:
                    auto.add(nom)
    except OSError:
        pass
    try:
        with open(os.path.join(sysrac, "var/lib/dpkg/status"), encoding="utf-8", errors="replace") as f:
            nom = None
            for l in f:
                if l.startswith("Package:"):
                    nom = l.split(":", 1)[1].strip()
                elif l.startswith("Status:") and "install ok installed" in l and nom:
                    installes.add(nom)
    except OSError:
        return None
    return installes - auto


def _applis_linux(profil):
    """[(nom, origine, identifiant)] origine ∈ apt, desktop, flatpak, snap."""
    sysrac, base = profil.get("systeme_racine"), profil["base"]
    res = []
    # Flatpak (système et utilisateur)
    for d in ([os.path.join(sysrac, "var/lib/flatpak/app")] if sysrac else []) + \
             [os.path.join(base, ".local/share/flatpak/app")]:
        try:
            for i in sorted(os.listdir(d)):
                if not i.startswith("."):
                    res.append((i.split(".")[-1], "flatpak", i))
        except OSError:
            pass
    if not sysrac:
        return res
    # Snap
    try:
        for f in sorted(os.listdir(os.path.join(sysrac, "var/lib/snapd/snaps"))):
            m = re.match(r"^([a-z0-9-]+)_\d+\.snap$", f)
            if m and m.group(1) in SNAPS:
                res.append((m.group(1), "snap", m.group(1)))
    except OSError:
        pass
    # Paquets avec une application dans le menu
    manuels = _paquets_manuels(sysrac)
    vus_desktop = set()
    if manuels is not None:
        info = os.path.join(sysrac, "var/lib/dpkg/info")
        for p in sorted(manuels):
            for lst in (os.path.join(info, p + ".list"), os.path.join(info, p + ":amd64.list")):
                try:
                    with open(lst, encoding="utf-8", errors="replace") as f:
                        desktops = [l.strip() for l in f if l.startswith("/usr/share/applications/")
                                    and l.strip().endswith(".desktop")]
                except OSError:
                    continue
                for dsk in desktops:
                    nom, cacher = _desktop_linux(os.path.join(sysrac, dsk.lstrip("/")))
                    if nom and not cacher:
                        ident = os.path.basename(dsk)[:-8]
                        vus_desktop.add(ident)
                        res.append((nom, "apt", p + "|" + ident))
                        break
                break
    else:
        # Fedora, Arch, openSUSE… : les applications du menu, retrouvées par leur identifiant
        for f in sorted(glob.glob(os.path.join(glob.escape(sysrac), "usr/share/applications/*.desktop"))):
            ident = os.path.basename(f)[:-8]
            nom, cacher = _desktop_linux(f)
            if nom and not cacher:
                res.append((nom, "desktop", ident))
    return res


def _installes():
    """(paquets Debian installés, flatpaks installés) sur NounoursOS."""
    try:
        r = subprocess.run(["dpkg-query", "-W", "-f", "${Package} ${db:Status-Abbrev}\n"], capture_output=True,
                           text=True, timeout=30)
        debs = {l.split()[0] for l in r.stdout.splitlines() if len(l.split()) > 1 and l.split()[1].startswith("ii")}
    except (OSError, subprocess.TimeoutExpired):
        debs = set()
    fps = set()
    if shutil.which("flatpak"):
        try:
            r = subprocess.run(["flatpak", "list", "--app", "--columns=application"], capture_output=True,
                               text=True, timeout=30)
            fps = {l.strip() for l in r.stdout.splitlines() if l.strip()}
        except (OSError, subprocess.TimeoutExpired):
            pass
    return debs, fps


def _paquet_debian(ident):
    """Paquet Debian qui fournit une application (identifiant AppStream ou .desktop)."""
    if not shutil.which("appstreamcli"):
        return None, None
    for i in (ident, ident + ".desktop"):
        try:
            r = subprocess.run(["appstreamcli", "get", "--no-color", i], capture_output=True, text=True, timeout=15)
        except (OSError, subprocess.TimeoutExpired):
            return None, None
        paquet = re.search(r"^Package:\s*(\S+)", r.stdout, re.M)
        if paquet:
            nom = re.search(r"^Name:\s*(.+)$", r.stdout, re.M)
            return paquet.group(1), (nom.group(1).strip() if nom else None)
    return None, None


def _cible(cle, origine, equivalent=False):
    nom, ref = C[cle]
    genre, ident = ref.split(":", 1)
    return {"nom": nom, "apt" if genre == "apt" else "flatpak": ident, "origine": origine,
            "equivalent": equivalent}


def applications(profil, deja=None):
    """Applications de l'ancien système et ce qu'on installe à la place.

    Renvoie (a_installer, deja_la, introuvables) :
      a_installer : [{cle, nom, origine, apt|flatpak, equivalent, defaut}]
      deja_la     : noms déjà présents sur NounoursOS
      introuvables: noms sans correspondance (listés dans le rapport)
    """
    debs, fps = deja if deja is not None else _installes()
    propositions, deja_la, introuvables = {}, [], []

    def ajouter(cible):
        ref = cible.get("apt") or cible.get("flatpak")
        if (cible.get("apt") in debs) or (cible.get("flatpak") in fps):
            if cible["nom"] not in deja_la:
                deja_la.append(cible["nom"])
            return
        if ref in propositions:
            if cible["origine"] not in propositions[ref]["origine"]:
                propositions[ref]["origine"] += ", " + cible["origine"]
            return
        cible["cle"] = "applis:" + ref
        cible["defaut"] = not cible["equivalent"]
        propositions[ref] = cible

    if profil["type"] == "windows":
        for a in applis_windows(profil, (debs, fps)):
            if a["deja_linux"] and a["nom"] not in deja_la:
                deja_la.append(a["linux"]["nom"] if a["linux"] else a["nom"])
            if a["linux"]:
                cible = dict(a["linux"])
                ajouter(cible)
                ref = cible.get("apt") or cible.get("flatpak")
                if ref in propositions:
                    propositions[ref]["defaut"] = propositions[ref]["defaut"] or a["linux_defaut"]
        return list(propositions.values()), deja_la, introuvables

    for nom, origine, ident in _applis_linux(profil):
        if origine == "flatpak":
            if IGNORER_LINUX.match(ident):
                continue
            connu = next((n for n, ref in C.values() if ref == "fp:" + ident), None)
            parties = ident.split(".")
            nom = connu or (parties[-2] if len(parties) > 2 and parties[-1].lower() in
                            ("client", "desktop", "studio", "app", "browser") else parties[-1])
            ajouter({"nom": nom, "flatpak": ident, "origine": f"{nom} (Flatpak)", "equivalent": False})
        elif origine == "snap":
            ajouter(_cible(SNAPS[ident], f"{ident} (Snap)"))
        else:
            if origine == "apt":
                paquet, ident = ident.split("|", 1)
            else:
                paquet = None
            if IGNORER_LINUX.match(ident) or IGNORER_LINUX.match(paquet or ""):
                continue
            if paquet and paquet in debs:
                if nom not in deja_la:
                    deja_la.append(nom)
                continue
            p, nom_as = _paquet_debian(ident)
            if not p and paquet:
                p = paquet if _existe_dans_debian(paquet) else None
            if p:
                ajouter({"nom": nom_as or nom, "apt": p, "origine": nom, "equivalent": False})
            else:
                introuvables.append(nom)
    return list(propositions.values()), deja_la, introuvables


def _existe_dans_debian(paquet):
    try:
        r = subprocess.run(["apt-cache", "show", "--no-all-versions", paquet], capture_output=True, text=True,
                           timeout=15)
        return r.returncode == 0 and "Package:" in r.stdout
    except (OSError, subprocess.TimeoutExpired):
        return False


# =====================================================================================
# Copie et installation
# =====================================================================================
def espace_libre(chemin=MAISON):
    try:
        s = os.statvfs(chemin)
        return s.f_bavail * s.f_frsize
    except OSError:
        return 0


def _rsync(source, cible, progression=None, garder_droits=False, seulement=None, exclure=()):
    os.makedirs(cible, exist_ok=True)
    cmd = ["rsync", "-rlt" + ("p" if garder_droits else ""), "--ignore-existing", "--info=progress2",
           "--no-inc-recursive", "--exclude", "desktop.ini", "--exclude", "Thumbs.db", "--exclude", "$RECYCLE.BIN",
           "--exclude", "My Music", "--exclude", "My Pictures", "--exclude", "My Videos", "--exclude", ".Trash-*"]
    for e in exclure:
        cmd += ["--exclude", e]
    if seulement:
        for s in seulement:
            cmd += ["--include", s, "--include", s + "/**"]
        cmd += ["--exclude", "*"]
    cmd += [source.rstrip("/") + "/", cible.rstrip("/") + "/"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, bufsize=1)
    for ligne in p.stdout:
        m = re.search(r"(\d+)%", ligne)
        if m and progression:
            progression(int(m.group(1)))
    return p.wait() in (0, 23, 24)      # 23/24 : quelques fichiers illisibles ou disparus, on continue


def _profils_mozilla(element):
    """Firefox / Thunderbird : ajoute les profils récupérés à côté de ceux qui existent déjà.

    Le dossier des profils est copié tel quel s'il n'y en a pas encore ; sinon chaque profil
    récupéré est copié sous un nouveau nom et devient le profil par défaut.
    """
    src, cible = element["source"], element["cible"]
    ini_src = os.path.join(src, "profiles.ini")
    if not os.path.isfile(ini_src):
        return _rsync(src, cible, exclure=element.get("exclure", ()))
    lu = configparser.RawConfigParser()
    lu.optionxform = str
    lu.read(ini_src, encoding="utf-8")
    profils = [(s, lu[s]) for s in lu.sections() if s.startswith("Profile") and lu[s].get("Path")]
    defaut_src = next((p["Path"] for s, p in profils if p.get("Default") == "1"), None)
    for s in lu.sections():                        # Firefox ≥ 67 : profil par défaut par installation
        if s.startswith("Install") and lu[s].get("Default"):
            defaut_src = lu[s]["Default"]
    os.makedirs(cible, exist_ok=True)
    ini = configparser.RawConfigParser()
    ini.optionxform = str
    ini_cible = os.path.join(cible, "profiles.ini")
    if os.path.isfile(ini_cible):
        ini.read(ini_cible, encoding="utf-8")
    if not ini.has_section("General"):
        ini["General"] = {"StartWithLastProfile": "1", "Version": "2"}
    numero = max([int(s[7:]) for s in ini.sections() if s.startswith("Profile") and s[7:].isdigit()] + [-1]) + 1
    ok = True
    nouveau_defaut = None
    for _s, p in profils:
        chemin_rel = p["Path"].replace("\\", "/")
        dossier_src = os.path.join(src, chemin_rel) if p.get("IsRelative", "1") == "1" else None
        if not dossier_src or not os.path.isdir(dossier_src):
            continue
        nom_dossier = os.path.basename(chemin_rel.rstrip("/")) + "-recupere"
        ok &= _rsync(dossier_src, os.path.join(cible, nom_dossier), exclure=element.get("exclure", ()))
        ini[f"Profile{numero}"] = {"Name": (p.get("Name") or "profil") + " (récupéré)", "IsRelative": "1",
                                   "Path": nom_dossier}
        if p["Path"] == defaut_src or (defaut_src is None and nouveau_defaut is None):
            nouveau_defaut = f"Profile{numero}"
        numero += 1
    if nouveau_defaut:
        for s in ini.sections():
            if s.startswith("Profile"):
                ini.remove_option(s, "Default")
            if s.startswith("Install"):
                ini.remove_section(s)
        ini[nouveau_defaut]["Default"] = "1"
        # Sans installs.ini, Firefox reprend le profil marqué par défaut au prochain lancement
        if os.path.exists(os.path.join(cible, "installs.ini")):
            os.replace(os.path.join(cible, "installs.ini"), os.path.join(cible, "installs.ini.avant-recuperation"))
    with open(ini_cible, "w", encoding="utf-8") as f:
        ini.write(f, space_around_delimiters=False)
    return ok


def appliquer_fond(chemin):
    for cmd in (["plasma-apply-wallpaperimage", chemin],):
        if shutil.which(cmd[0]):
            try:
                return subprocess.run(cmd, capture_output=True, timeout=30).returncode == 0
            except (OSError, subprocess.TimeoutExpired):
                return False
    return False


# --- OBS venu de Windows ---------------------------------------------------------------
# Sources Windows → équivalents Linux (les autres, comme browser_source sans obs-browser, restent telles quelles)
OBS_SOURCES = {
    "wasapi_output_capture": "pulse_output_capture", "wasapi_process_output_capture": "pulse_output_capture",
    "wasapi_input_capture": "pulse_input_capture", "dshow_input": "v4l2_input",
    "text_gdiplus": "text_ft2_source", "text_gdiplus_v2": "text_ft2_source", "text_gdiplus_v3": "text_ft2_source",
    "monitor_capture": "pipewire-screen-capture-source", "game_capture": "pipewire-screen-capture-source",
    "window_capture": "pipewire-window-capture-source",
}
_CHEMIN_WIN = re.compile(r"^[A-Za-z]:[\\/]+Users[\\/]+[^\\/]+[\\/]+(?:(OneDrive[^\\/]*)[\\/]+)?"
                         r"(Desktop|Documents|Downloads|Music|Pictures|Videos)(?:[\\/]+(.*))?$", re.I)


def _obs_ini(chemin):
    """Lit un .ini d'OBS (UTF-8 avec BOM possible) en gardant l'ordre et la casse des clés."""
    secs, cur = {}, None
    try:
        lignes = open(chemin, encoding="utf-8-sig", errors="replace").read().splitlines()
    except OSError:
        return None
    for l in lignes:
        m = re.match(r"^\[(.+)\]$", l.strip())
        if m:
            cur = secs.setdefault(m.group(1), {})
        elif cur is not None and "=" in l:
            k, v = l.split("=", 1)
            cur[k] = v
    return secs


def _obs_ecrire_ini(chemin, secs):
    with open(chemin + ".tmp", "w", encoding="utf-8") as f:
        for s, kv in secs.items():
            f.write(f"[{s}]\n" + "".join(f"{k}={v}\n" for k, v in kv.items()) + "\n")
    os.replace(chemin + ".tmp", chemin)


def _obs_chemin(v, maison):
    """C:\\Users\\x\\Videos\\a.mp4 → ~/Vidéos/a.mp4 ; None si ce n'est pas un chemin du compte Windows."""
    m = _CHEMIN_WIN.match(v.replace("\\\\", "\\"))
    if not m:
        return None
    reste = re.split(r"[\\/]+", m.group(3)) if m.group(3) else []
    if m.group(1):                                     # OneDrive : copié tel quel dans ~/OneDrive
        return os.path.join(maison, "OneDrive", m.group(2), *reste)
    xdg = {w.lower(): (x, fr) for w, x, fr in W.DOSSIERS}[m.group(2).lower()]
    base = W.dossier_xdg(*xdg) if maison == MAISON else os.path.join(maison, xdg[1])
    return os.path.join(base, *reste)


def adapter_obs(dossier, maison=None):
    """Rend utilisable sous Linux une configuration d'OBS copiée depuis Windows (sans rien perdre) :
    - OBS 31+ range les réglages du compte dans user.ini, OBS 30 (Debian 13) seulement dans global.ini ;
    - Renderer=Direct3D 11 fait planter OBS au démarrage, [Locations] pointe vers C:\\Users ;
    - chemins des enregistrements et des fichiers des scènes → dossiers du compte Linux ;
    - sources Windows (audio WASAPI, texte GDI+, captures) → PulseAudio, FreeType, PipeWire.
    Une copie « .windows » de chaque fichier modifié est gardée. Renvoie le nombre de fichiers modifiés."""
    maison = maison or MAISON
    glob_ini = os.path.join(dossier, "global.ini")
    g = _obs_ini(glob_ini)
    if g is None:
        return 0
    modifies = 0

    def sauver(chemin):
        if not os.path.exists(chemin + ".windows"):
            shutil.copy2(chemin, chemin + ".windows")

    avant = json.dumps(g, sort_keys=True)
    u = _obs_ini(os.path.join(dossier, "user.ini")) or {}
    for sec, kv in u.items():
        g.setdefault(sec, {}).update(kv)
    if any(re.match(r"^[A-Za-z]:", v) for v in g.get("Locations", {}).values()):
        g.pop("Locations", None)
    if g.get("Video", {}).get("Renderer", "").startswith("Direct3D"):
        del g["Video"]["Renderer"]
    for k in [k for k, v in g.get("CrashHandler", {}).items() if re.match(r"^[A-Za-z]:", v)]:
        del g["CrashHandler"][k]
    if json.dumps(g, sort_keys=True) != avant:
        sauver(glob_ini)
        _obs_ecrire_ini(glob_ini, g)
        modifies += 1

    videos = W.dossier_xdg("VIDEOS", "Vidéos") if maison == MAISON else os.path.join(maison, "Vidéos")
    for ini in glob.glob(os.path.join(dossier, "basic", "profiles", "*", "basic.ini")):
        p = _obs_ini(ini)
        change = False
        for kv in (p or {}).values():
            for k, v in kv.items():
                if re.match(r"^[A-Za-z]:[\\/]", v) and k.lower().endswith(("filepath", "path")):
                    kv[k] = _obs_chemin(v, maison) or videos       # autre disque (F:\…) : dossier Vidéos
                    change = True
        if change:
            sauver(ini)
            _obs_ecrire_ini(ini, p)
            modifies += 1

    def remplacer(o):
        if isinstance(o, dict):
            change = False
            if o.get("id") in OBS_SOURCES:
                ancien = o["id"]
                o["id"] = o["versioned_id"] = OBS_SOURCES[ancien]
                reg = o.setdefault("settings", {})
                if ancien.startswith("wasapi"):
                    reg["device_id"] = "default"
                change = True
            for k, v in o.items():
                if isinstance(v, str):
                    n = _obs_chemin(v, maison)
                    if n:
                        o[k] = n
                        change = True
                elif remplacer(v):
                    change = True
            return change
        if isinstance(o, list):
            return any([remplacer(x) for x in o])
        return False

    for js in glob.glob(os.path.join(dossier, "basic", "scenes", "*.json")):
        try:
            with open(js, encoding="utf-8-sig") as f:
                d = json.load(f)
        except (OSError, ValueError):
            continue
        if remplacer(d):
            sauver(js)
            with open(js + ".tmp", "w", encoding="utf-8") as f:
                json.dump(d, f, ensure_ascii=False, indent=4)
            os.replace(js + ".tmp", js)
            modifies += 1
    return modifies


def copier(element, progression=None):
    """Copie un fichier, un dossier ou des réglages. Renvoie True si tout s'est bien passé."""
    cle = element["cle"]
    if cle == "reglages:favoris":
        W.ecrire_favoris(element["favoris"], element["cible"])
        return True
    if cle == "reglages:fond":
        os.makedirs(os.path.dirname(element["cible"]), exist_ok=True)
        if not os.path.exists(element["cible"]):
            shutil.copyfile(element["source"], element["cible"])
        appliquer_fond(element["cible"])
        return True
    if cle in ("reglages:firefox", "reglages:thunderbird"):
        return _profils_mozilla(element)
    garder = cle in ("reglages:ssh", "reglages:gnupg")
    ok = _rsync(element["source"], element["cible"], progression, garder_droits=garder,
                seulement=element.get("seulement"), exclure=element.get("exclure", ()))
    if ok and cle == "reglages:obs":
        try:
            adapter_obs(element["cible"])
        except Exception:                       # jamais bloquant : la copie brute est faite
            pass
    if garder:
        try:
            os.chmod(element["cible"], 0o700)
            for racine, ds, fs in os.walk(element["cible"]):
                for f in fs:
                    p = os.path.join(racine, f)
                    os.chmod(p, 0o644 if f.endswith(".pub") or f == "known_hosts" else 0o600)
        except OSError:
            pass
    return ok


def commandes_installation(applis, helper):
    """Une commande pour les paquets Debian (un seul mot de passe), une pour Flathub."""
    debs = [a["apt"] for a in applis if a.get("apt")]
    fps = [a["flatpak"] for a in applis if a.get("flatpak")]
    cmds = []
    if debs:
        cmds.append(("Debian", ["pkexec", helper, "magasin", "installer-plusieurs", *debs]))
    if fps:
        cmds.append(("Flathub", ["sh", "-c", 'flatpak remote-add --user --if-not-exists flathub "$1" && shift && '
                                 'flatpak install --user -y --noninteractive flathub "$@"', "sh",
                                 "https://dl.flathub.org/repo/flathub.flatpakrepo", *fps]))
    return cmds


def rapport(profil, faits, echecs, applis, deja_la, introuvables):
    """Écrit le compte rendu dans Documents et renvoie son chemin."""
    doc = W.dossier_xdg("DOCUMENTS", "Documents")
    os.makedirs(doc, exist_ok=True)
    chemin = os.path.join(doc, f"Récupération depuis {profil['systeme']}.txt".replace("/", "-"))
    l = [f"Récupération depuis {profil['systeme']} (compte « {profil['compte']} »)",
         time.strftime("Le %d/%m/%Y à %H:%M"), ""]
    if faits:
        l += ["Récupéré :"] + [f"  - {t}" for t in faits] + [""]
    if echecs:
        l += ["Pas entièrement récupéré (fichiers illisibles ou disque plein) :"] + [f"  - {t}" for t in echecs] + [""]
    if applis:
        l += ["Applications installées :"]
        for a in applis:
            l.append(f"  - {a['nom']}" + (f" (à la place de {a['origine']})" if a.get("equivalent") else ""))
        l.append("")
    if deja_la:
        l += ["Déjà présentes sur NounoursOS : " + ", ".join(sorted(deja_la)), ""]
    if introuvables:
        l += ["Sans équivalent trouvé automatiquement (cherchez-les dans le Magasin) :",
              "  " + ", ".join(sorted(set(introuvables))), ""]
    l += ["Rien n'a été modifié sur l'ancien système."]
    with open(chemin, "w", encoding="utf-8") as f:
        f.write("\n".join(l) + "\n")
    return chemin
