"""Pack de thèmes NounoursOS : appliquer un thème complet d'un coup.

Un thème (défini dans iso/assets/themes.py → /usr/share/nounoursos/themes/themes.json) règle :
couleurs, style des applis, décoration des fenêtres, icônes, pointeur, sons, police,
effets de KWin et fond d'écran. Le choix est gardé dans ~/.config/nounoursos/apparence.conf
(clés « pack » et « theme »). N'utilise pas Qt directement.
"""
import glob
import json
import os
import shutil
import subprocess

from . import DATA, WALLPAPERS, DEMO, HONEY, CONFIG_DIR, read_conf, write_conf, teinte_de, fond_anime

FICHIER = os.path.join(DATA, "themes", "themes.json")
APERCUS = os.path.join(DATA, "themes", "apercus")


def liste():
    try:
        with open(FICHIER, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def theme(ident):
    return next((t for t in liste() if t["id"] == ident), None)


def actuel():
    """(id du thème, mode « clair »/« sombre »)."""
    c = read_conf("apparence.conf", {"pack": "origami", "theme": "clair"})
    t = theme(c.get("pack")) or theme("origami")
    mode = c.get("theme", "clair")
    if t and mode not in t["modes"]:
        mode = t["modes"][0]
    return (t["id"] if t else "origami"), mode


def _run(cmd):
    if DEMO:
        print("[demo]", " ".join(cmd))
        return 0
    try:
        return subprocess.run(cmd, capture_output=True, timeout=30).returncode
    except (OSError, subprocess.TimeoutExpired):
        return 1


def _kw(fichier, groupe, cle, valeur):
    groupes = []
    for g in (groupe if isinstance(groupe, list) else [groupe]):
        groupes += ["--group", g]
    _run(["kwriteconfig6", "--file", fichier, *groupes, "--key", cle, str(valeur)])


def _police(nom, taille):
    return f"{nom},{taille},-1,5,400,0,0,0,0,0,0,0,0,0,0,1"


def nom_couleurs(t, mode, accent=None):
    if t["couleurs"] is None:            # Origami : schéma de la teinte
        teinte = teinte_de(accent or read_conf("apparence.conf", {"accent": HONEY}).get("accent"))
        return f"NounoursOS{teinte}{'Sombre' if mode == 'sombre' else 'Clair'}"
    return t["couleurs"].get(mode) or next(iter(t["couleurs"].values()))


def appliquer(ident, mode=None, fond=True, accent=None, disposition=True):
    """Applique un thème. Renvoie le mode réellement appliqué.
    disposition=False : ne touche ni à la barre ni au dock (réapplication après un changement de disposition)."""
    t = theme(ident) or theme("origami")
    if not t:
        return None
    if mode not in t["modes"]:
        mode = t["modes"][0]
    _run(["plasma-apply-colorscheme", nom_couleurs(t, mode, accent)])
    write_conf("apparence.conf", {"pack": t["id"], "theme": mode})
    if fond:
        _fond(t)
    _apparence(t, mode)
    _applis_kde(t, mode)
    if disposition:
        _disposition(t)
    return mode


BOUTONS = {"mac": ("XIA", ""), "classique": ("M", "IAX"), "galet": ("M", "IAX")}


def disposition_actuelle():
    try:
        with open(os.path.join(CONFIG_DIR, "disposition")) as f:
            d = f.read().strip()
    except OSError:
        d = ""
    return d if d in BOUTONS else "classique"


def changer_disposition(dispo, boutons=None):
    """Barre et dock recréés pour la disposition (applications épinglées gardées, fond et widgets du bureau
    intacts), boutons des fenêtres du bon côté. Sans passer par le thème global : il remettrait les couleurs
    et le fond par défaut."""
    changer_disposition_boutons(boutons or BOUTONS[dispo])
    if DEMO:
        print("[demo] disposition", dispo)
        return True
    os.makedirs(CONFIG_DIR, exist_ok=True)
    with open(os.path.join(CONFIG_DIR, "disposition"), "w") as f:
        f.write(dispo + "\n")
    from . import barre
    return barre.reconstruire()


def _disposition(t):
    """Un thème qui a sa propre disposition (Mac) la met en place ; on garde celle d'avant pour la remettre
    quand on change de thème. Si l'utilisateur a changé lui-même de disposition entre-temps, on n'y touche pas."""
    voulue = t.get("disposition")
    c = read_conf("apparence.conf", {"disposition_avant": ""})
    avant = c.get("disposition_avant", "")
    actuelle = disposition_actuelle()
    if voulue:
        if actuelle != voulue:
            write_conf("apparence.conf", {"disposition_avant": actuelle})
            changer_disposition(voulue, tuple(t.get("boutons") or BOUTONS[voulue]))
        elif t.get("boutons"):
            changer_disposition_boutons(t["boutons"])
    elif avant in BOUTONS:
        write_conf("apparence.conf", {"disposition_avant": ""})
        if actuelle != avant:
            changer_disposition(avant)


def changer_disposition_boutons(boutons):
    """Boutons des fenêtres : à gauche (XIA, façon Mac) ou à droite (IAX), puis KWin relit sa configuration."""
    gauche, droite = boutons
    for groupe in ("org.kde.kdecoration2", "org.kde.kdecoration3"):
        _kw("kwinrc", groupe, "ButtonsOnLeft", gauche)
        _kw("kwinrc", groupe, "ButtonsOnRight", droite)
    _run(["gdbus", "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/KWin",
          "--method", "org.kde.KWin.reconfigure"])


def oublier_disposition():
    """L'utilisateur choisit lui-même sa disposition : elle ne sera plus remise en changeant de thème."""
    write_conf("apparence.conf", {"disposition_avant": ""})


def _applis_kde(t, mode):
    """Kate et KWrite suivent le mode du thème (leur choix automatique ne connaît que Breeze)."""
    if t.get("style") != "NounoursOS":
        for f in ("katerc", "kwriterc"):
            _kw(f, "KTextEditor Renderer", "Auto Color Theme Selection", "true")
        return
    nom = "NounoursOS Sombre" if mode == "sombre" else "NounoursOS Clair"
    for f in ("katerc", "kwriterc"):
        _kw(f, "KTextEditor Renderer", "Auto Color Theme Selection", "false")
        _kw(f, "KTextEditor Renderer", "Color Theme", nom)


def changer_mode(mode):
    """Clair ↔ sombre en gardant le thème (les fonds et effets ne changent pas)."""
    ident, _ = actuel()
    t = theme(ident)
    if not t or mode not in t["modes"]:
        return None
    _run(["plasma-apply-colorscheme", nom_couleurs(t, mode)])
    if t["style"] == "NounoursOS" and (DEMO or os.path.isdir(f"/usr/share/Kvantum/{nom_couleurs(t, mode)}")):
        _kw("Kvantum/kvantum.kvconfig", "General", "theme", nom_couleurs(t, mode))
        _transparence()
    icones = t["icones"].get(mode)
    if icones:
        _icones(icones)
    _applis_kde(t, mode)
    write_conf("apparence.conf", {"theme": mode})
    return mode


def _transparence():
    """Le style Kvantum vient de changer : y reporter la transparence des fenêtres choisie."""
    if DEMO:
        return
    from . import transparence
    if transparence.niveau() != "aucune":
        try:
            transparence.appliquer()
        except OSError:
            pass


def _icones(nom):
    if not os.path.isdir(f"/usr/share/icons/{nom}") and not DEMO:
        return
    outil = next(iter(glob.glob("/usr/lib/*/libexec/plasma-changeicons")), None)
    if outil:
        _run([outil, nom])
    else:
        _kw("kdeglobals", "Icons", "Theme", nom)


def _apparence(t, mode):
    # Style des applis : Kvantum NounoursOS assorti au schéma (Oxygen pour Rétro)
    couleurs = nom_couleurs(t, mode)
    moteur = any(os.path.exists(f"/usr/lib/{a}/qt6/plugins/styles/libkvantum.so")
                 for a in ("x86_64-linux-gnu", "aarch64-linux-gnu"))
    if t["style"] == "NounoursOS" and (DEMO or (moteur and os.path.isdir(f"/usr/share/Kvantum/{couleurs}"))):
        _kw("Kvantum/kvantum.kvconfig", "General", "theme", couleurs)
        _kw("kdeglobals", "KDE", "widgetStyle", "kvantum")
        _transparence()
    else:
        _kw("kdeglobals", "KDE", "widgetStyle", "Oxygen" if t["style"] == "Oxygen" else "Breeze")
    # Barres et menus (style Plasma NounoursOS) et sélecteur de fenêtres en vignettes
    style_plasma = t.get("plasma", "nounoursos")
    if not DEMO and not os.path.isdir(f"/usr/share/plasma/desktoptheme/{style_plasma}"):
        style_plasma = "nounoursos"
    if DEMO or os.path.isdir(f"/usr/share/plasma/desktoptheme/{style_plasma}"):
        _run(["plasma-apply-desktoptheme", style_plasma])
    _kw("kwinrc", "TabBox", "LayoutName", "thumbnail_grid")
    # Décoration des fenêtres (nounoursos, nounoursos_mac… : décorations QML pour Aurorae)
    if t["deco"] == "oxygen":
        _kw("kwinrc", "org.kde.kdecoration2", "library", "org.kde.oxygen")
        _kw("kwinrc", "org.kde.kdecoration2", "theme", "Oxygen")
    else:
        deco = f"kwin4_decoration_qml_{t['deco']}"
        if not DEMO and not os.path.isdir(f"/usr/share/kwin/decorations/{deco}"):
            deco = "kwin4_decoration_qml_nounoursos"
        _kw("kwinrc", "org.kde.kdecoration2", "library", "org.kde.kwin.aurorae")
        _kw("kwinrc", "org.kde.kdecoration2", "theme", deco)
    # Icônes, pointeur, sons
    if t["icones"].get(mode):
        _icones(t["icones"][mode])
    nom, taille = t["pointeur"]
    if DEMO or os.path.isdir(f"/usr/share/icons/{nom}/cursors"):
        _run(["plasma-apply-cursortheme", "--size", str(taille), nom])
        _kw("kcminputrc", "Mouse", "cursorSize", taille)
    sons = t["sons"].lower() if t["sons"] == "NounoursOS" else t["sons"]
    if DEMO or os.path.isdir(f"/usr/share/sounds/{sons}"):
        _kw("kdeglobals", "Sounds", "Theme", sons)
    # Police
    police, pt = t["police"]
    for cle in ("font", "menuFont", "toolBarFont"):
        _kw("kdeglobals", "General", cle, _police(police, pt))
    _kw("kdeglobals", "General", "smallestReadableFont", _police(police, max(8, pt - 2)))
    _kw("kdeglobals", "WM", "activeFont", _police(police, pt))
    # Effets de KWin
    e = t["effets"]
    _kw("kwinrc", "Plugins", "blurEnabled", "true" if e["flou"] else "false")
    if e["flou"]:
        _kw("kwinrc", "Effect-blur", "BlurStrength", e["flou"])
    _kw("kwinrc", "Plugins", "translucencyEnabled", "true" if e["transparence"] else "false")
    _kw("kwinrc", "Plugins", "wobblywindowsEnabled", "true" if e["gelee"] else "false")
    # Réduire une fenêtre : effet « génie » (lampe magique) qui l'aspire vers le dock, sinon l'effet par défaut
    _kw("kwinrc", "Plugins", "magiclampEnabled", "true" if e.get("lampe") else "false")
    _kw("kwinrc", "Plugins", "squashEnabled", "false" if e.get("lampe") else "true")
    _kw("kdeglobals", "KDE", "AnimationDurationFactor", e["animations"])
    _run(["gdbus", "call", "--session", "--dest", "org.kde.KWin", "--object-path", "/KWin",
          "--method", "org.kde.KWin.reconfigure"])


def _fond(t):
    conf = read_conf("apparence.conf", {"fond": "image", "accent": HONEY})
    if t["fond"] is None:                 # Origami : fond de la teinte (ou fond animé)
        teinte = teinte_de(conf.get("accent"))
        if conf.get("fond") == "anime":
            fond_anime(teinte)
            return
        d = os.path.join(WALLPAPERS, "NounoursOS" if teinte == "Miel" else "NounoursOS-" + teinte)
    else:
        d = t["fond"]
        if conf.get("fond") == "anime":
            write_conf("apparence.conf", {"fond": "image"})
    if DEMO or os.path.isdir(d):
        _run(["plasma-apply-wallpaperimage", d])


def apercu(ident):
    p = os.path.join(APERCUS, f"{ident}.png")
    return p if os.path.exists(p) else None


def manquants(ident):
    """Paquets à installer pour ce thème (icônes, style…), d'après ce qui est présent."""
    t = theme(ident)
    if not t:
        return []
    besoin = []
    if t["style"] == "Oxygen" and not glob.glob("/usr/lib/*/qt6/plugins/styles/*oxygen*"):
        besoin.append("kde-style-oxygen-qt6")
    for nom in t["icones"].values():
        if nom.startswith("Papirus") and not os.path.isdir("/usr/share/icons/Papirus"):
            besoin.append("papirus-icon-theme")
        if nom == "oxygen" and not os.path.isdir("/usr/share/icons/oxygen"):
            besoin.append("oxygen-icon-theme")
    if t["pointeur"][0].startswith("Oxygen") and not os.path.isdir(f"/usr/share/icons/{t['pointeur'][0]}"):
        besoin.append("oxygencursors")
    if t["police"][0] == "Atkinson Hyperlegible" and not shutil.which("fc-list") is None:
        if "Atkinson" not in subprocess.run(["fc-list"], capture_output=True, text=True).stdout:
            besoin.append("fonts-atkinson-hyperlegible")
    return sorted(set(besoin))
