#!/usr/bin/env python3
"""Pack de thèmes NounoursOS (source unique).

Un thème change d'un coup : couleurs (schéma KDE), style des applis, décoration des fenêtres,
icônes, pointeur, sons, police, effets de KWin et fond d'écran.

Génère dans desktop/includes.chroot/usr/share/ :
  - color-schemes/NounoursOS<Theme><Clair|Sombre>.colors (sauf Origami : make-themes.py)
  - wallpapers/NounoursOS-Theme-<Theme>/ (fond d'écran Plasma)
  - nounoursos/themes/themes.json (lu par nounoursos-theme et Paramètres) + apercus/<id>.png
Usage : python3 iso/assets/themes.py   (rsvg-convert requis)
"""
import base64
import json
import math
import os
import random
import subprocess
import sys
import tempfile

ICI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ICI)
from identite import fond_svg, logo_groupe  # noqa: E402

SHARE = os.path.join(ICI, "..", "desktop", "includes.chroot", "usr", "share")
SORTIE = os.path.join(SHARE, "nounoursos", "themes")

# --- Définition des thèmes ---------------------------------------------------------------
# palette : fenetre, vue, bouton, entete, texte, texte_doux, accent, lien, texte_selection
THEMES = [
    {"id": "origami", "nom": "Origami", "desc": "L'ourson de NounoursOS : miel sur prune, avec ses six teintes.",
     "modes": ["clair", "sombre"], "teintes": True,
     "style": "NounoursOS", "deco": "nounoursos", "icones": {"clair": "NounoursOS-Icones-Origami", "sombre": "NounoursOS-Icones-Origami-Sombre"},
     "pointeur": ["NounoursOS", 24], "sons": "NounoursOS", "police": ["Inter", 10],
     "effets": {"flou": 6, "transparence": False, "gelee": False, "animations": 1.0}},
    {"id": "verre", "nom": "Verre", "desc": "Barres, dock et menus en verre clair qui laisse voir le fond, avec des reflets sur les bords.",
     "modes": ["clair", "sombre"],
     "palettes": {
         "clair": {"fenetre": "#E6EFF8", "vue": "#F7FAFD", "bouton": "#F2F7FC", "entete": "#CFE0F2",
                   "texte": "#13263B", "doux": "#5B6F86", "accent": "#2E7DD7", "lien": "#1F64B5",
                   "selection_texte": "#FFFFFF"},
         "sombre": {"fenetre": "#152435", "vue": "#0F1B29", "bouton": "#1C2E43", "entete": "#1A3049",
                    "texte": "#E6F0FA", "doux": "#93A9C2", "accent": "#4EA3F2", "lien": "#7CBBF7",
                    "selection_texte": "#FFFFFF"}},
     "style": "NounoursOS", "deco": "nounoursos", "icones": {"clair": "NounoursOS-Icones-Verre", "sombre": "NounoursOS-Icones-Verre-Sombre"},
     "pointeur": ["NounoursOS-Verre", 24], "sons": "NounoursOS", "police": ["Inter", 10],
     "plasma": "nounoursos-verre",
     "effets": {"flou": 15, "transparence": False, "gelee": False, "animations": 1.0}},
    {"id": "neon", "nom": "Néon", "desc": "Nuit violette, magenta et cyan : le thème des joueurs et des streamers.",
     "modes": ["sombre"],
     "palettes": {
         "sombre": {"fenetre": "#100C22", "vue": "#0A0818", "bouton": "#1A1435", "entete": "#160F2E",
                    "texte": "#F2ECFF", "doux": "#9C8FC4", "accent": "#FF2BD6", "lien": "#22E5FF",
                    "selection_texte": "#FFFFFF"}},
     "style": "NounoursOS", "deco": "nounoursos", "icones": {"sombre": "NounoursOS-Icones-Neon-Sombre"},
     "pointeur": ["NounoursOS-Neon", 24], "sons": "NounoursOS", "police": ["Inter", 10],
     "effets": {"flou": 10, "transparence": False, "gelee": False, "animations": 0.8}},
    {"id": "retro", "nom": "Rétro", "desc": "Le PC d'antan : icônes et pointeur en pixels, reflets Oxygen et fenêtres en gelée.",
     "modes": ["clair"],
     "palettes": {
         "clair": {"fenetre": "#E0DFDE", "vue": "#FFFFFF", "bouton": "#E8E7E6", "entete": "#D3D1CF",
                   "texte": "#1F1C1B", "doux": "#7F7A77", "accent": "#3C79B6", "lien": "#2A5F96",
                   "selection_texte": "#FFFFFF"}},
     "style": "Oxygen", "deco": "oxygen", "icones": {"clair": "NounoursOS-Icones-Retro"},
     "pointeur": ["NounoursOS-Retro", 24], "sons": "oxygen", "police": ["Noto Sans", 10],
     "effets": {"flou": 0, "transparence": False, "gelee": True, "animations": 1.0}},
    {"id": "papier", "nom": "Papier", "desc": "Calme et lisible : papier crème, encre et peu d'effets.",
     "modes": ["clair", "sombre"],
     "palettes": {
         "clair": {"fenetre": "#F3EEE4", "vue": "#FBF8F2", "bouton": "#F7F3EB", "entete": "#E9E2D4",
                   "texte": "#2B2A28", "doux": "#7A746A", "accent": "#3C6E71", "lien": "#2F5A5D",
                   "selection_texte": "#FFFFFF"},
         "sombre": {"fenetre": "#22211F", "vue": "#1B1A18", "bouton": "#2B2A27", "entete": "#2A2825",
                    "texte": "#ECE6DA", "doux": "#A49D90", "accent": "#7FB3B6", "lien": "#9CC8CA",
                    "selection_texte": "#101010"}},
     "style": "NounoursOS", "deco": "nounoursos", "icones": {"clair": "NounoursOS-Icones-Papier", "sombre": "NounoursOS-Icones-Papier-Sombre"},
     "pointeur": ["NounoursOS-Papier", 24], "sons": "NounoursOS", "police": ["Inter", 10],
     "effets": {"flou": 0, "transparence": False, "gelee": False, "animations": 0.7}},
    {"id": "foret", "nom": "Forêt", "desc": "Mousse, sapins et brume du matin, pour travailler au calme.",
     "modes": ["clair", "sombre"],
     "palettes": {
         "clair": {"fenetre": "#EAF1E8", "vue": "#F7FAF5", "bouton": "#F1F6EF", "entete": "#D8E5D3",
                   "texte": "#1C2A1E", "doux": "#62745F", "accent": "#3F8E3C", "lien": "#2F6F2D",
                   "selection_texte": "#FFFFFF"},
         "sombre": {"fenetre": "#15201A", "vue": "#101914", "bouton": "#1C2A22", "entete": "#1A2820",
                    "texte": "#E3EEE3", "doux": "#93AA95", "accent": "#6CC06A", "lien": "#8ED98C",
                    "selection_texte": "#0B140D"}},
     "style": "NounoursOS", "deco": "nounoursos", "icones": {"clair": "NounoursOS-Icones-Foret", "sombre": "NounoursOS-Icones-Foret-Sombre"},
     "pointeur": ["NounoursOS-Foret", 24], "sons": "NounoursOS", "police": ["Inter", 10],
     "effets": {"flou": 6, "transparence": False, "gelee": False, "animations": 1.0}},
    {"id": "contraste", "nom": "Contraste élevé", "desc": "Noir et blanc francs, icônes à bord épais, gros pointeur, police très lisible, "
     "sans transparence ni animation.",
     "modes": ["sombre", "clair"],
     "palettes": {
         "sombre": {"fenetre": "#000000", "vue": "#000000", "bouton": "#141414", "entete": "#000000",
                    "texte": "#FFFFFF", "doux": "#D0D0D0", "accent": "#FFD400", "lien": "#5CC8FF",
                    "selection_texte": "#000000"},
         "clair": {"fenetre": "#FFFFFF", "vue": "#FFFFFF", "bouton": "#F0F0F0", "entete": "#FFFFFF",
                   "texte": "#000000", "doux": "#303030", "accent": "#0040A8", "lien": "#00307E",
                   "selection_texte": "#FFFFFF"}},
     "style": "NounoursOS", "deco": "nounoursos", "icones": {"clair": "NounoursOS-Icones-Contraste", "sombre": "NounoursOS-Icones-Contraste-Sombre"},
     "pointeur": ["NounoursOS-Contraste", 48], "sons": "NounoursOS", "police": ["Atkinson Hyperlegible", 12],
     "effets": {"flou": 0, "transparence": False, "gelee": False, "animations": 0.0}},
    {"id": "mac", "nom": "Mac", "desc": "L'esprit du Mac : barre de menus transparente avec le nom de l'application, "
     "dock en verre avec ses points sous les applications ouvertes, Téléchargements et Corbeille, calendrier et "
     "horloge à aiguilles sur le bureau, feux tricolores, effet génie et baie au coucher du soleil, de nuit le soir.",
     "modes": ["clair", "sombre"],
     "palettes": {
         "clair": {"fenetre": "#ECECEC", "vue": "#FFFFFF", "bouton": "#FFFFFF", "entete": "#E8E8E8",
                   "texte": "#1D1D1F", "doux": "#86868B", "accent": "#007AFF", "lien": "#0068DA",
                   "selection_texte": "#FFFFFF"},
         "sombre": {"fenetre": "#2A2A2C", "vue": "#1E1E1E", "bouton": "#3A3A3C", "entete": "#2C2C2E",
                    "texte": "#F5F5F7", "doux": "#98989D", "accent": "#0A84FF", "lien": "#409CFF",
                    "selection_texte": "#FFFFFF"}},
     "style": "NounoursOS", "deco": "nounoursos_mac",
     "icones": {"clair": "NounoursOS-Icones-Mac", "sombre": "NounoursOS-Icones-Mac-Sombre"},
     "pointeur": ["NounoursOS-Mac", 24], "sons": "NounoursOS", "police": ["Inter", 10],
     "plasma": "nounoursos-mac", "disposition": "mac", "boutons": ["XIA", ""],
     "effets": {"flou": 12, "transparence": False, "gelee": False, "animations": 1.0, "lampe": True},
     "fond_sombre": True},
    {"id": "galet", "nom": "Galet", "desc": "Blanc et tout en douceur, comme les téléphones Samsung (One UI) : cartes "
     "blanches sur fond gris perle, bleu Samsung, fenêtres et menus très arrondis, titres en gras, barre en pilule "
     "et icônes rondes. Le soir, noir profond aux cartes grises.",
     "modes": ["clair", "sombre"],
     "palettes": {
         # One UI : page gris perle presque blanche, cartes blanches, texte presque noir, bleu Samsung ;
         # en sombre, fond noir (écrans OLED) et cartes gris anthracite
         "clair": {"fenetre": "#F6F6F8", "vue": "#FFFFFF", "bouton": "#FFFFFF", "entete": "#F6F6F8",
                   "texte": "#111114", "doux": "#7B7B83", "accent": "#2D7FF9", "lien": "#1C6AE0",
                   "selection_texte": "#FFFFFF"},
         "sombre": {"fenetre": "#000000", "vue": "#17171A", "bouton": "#26262A", "entete": "#000000",
                    "texte": "#FAFAFC", "doux": "#9D9DA5", "accent": "#4A94FF", "lien": "#79AFFF",
                    "selection_texte": "#FFFFFF"}},
     "style": "NounoursOS", "deco": "nounoursos_galet",
     "icones": {"clair": "NounoursOS-Icones-Galet", "sombre": "NounoursOS-Icones-Galet-Sombre"},
     "pointeur": ["NounoursOS", 24], "sons": "NounoursOS", "police": ["Inter", 10],
     "plasma": "nounoursos-galet", "disposition": "galet", "boutons": ["M", "IAX"],
     "effets": {"flou": 10, "transparence": False, "gelee": False, "animations": 1.0},
     "fond_sombre": True},
]


# --- Schémas de couleurs --------------------------------------------------------------------
def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _s(t):
    return ",".join(str(max(0, min(255, int(round(v))))) for v in t)


def _mix(a, b, t):
    a, b = _rgb(a) if isinstance(a, str) else a, _rgb(b) if isinstance(b, str) else b
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def schema(theme, mode):
    p = theme["palettes"][mode]
    sombre = mode == "sombre"
    base = os.path.join(ICI, "breeze", "BreezeDark.colors" if sombre else "BreezeLight.colors")
    fonds = {"Window": p["fenetre"], "View": p["vue"], "Button": p["bouton"], "Header": p["entete"],
             "Header][Inactive": p["fenetre"], "Tooltip": p["vue"], "Complementary": "#101018" if not sombre else p["vue"],
             "Selection": p["accent"]}
    out, section = [], ""
    for line in open(base, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.startswith("["):
            section = line.strip("[]")
            out.append(line)
            continue
        if "=" not in line:
            out.append(line)
            continue
        k, v = line.split("=", 1)
        nom_sec = section.replace("Colors:", "")
        if section == "General" and k.startswith("Name"):
            if k != "Name":
                continue
            v = f"NounoursOS {theme['nom']} ({mode})"
        elif section == "General" and k == "ColorScheme":
            v = nom_fichier(theme, mode)
        elif section.startswith("Colors:") and nom_sec in fonds:
            fond = fonds[nom_sec]
            texte = p["selection_texte"] if nom_sec == "Selection" else (
                "#F2F2F2" if nom_sec == "Complementary" and not sombre else p["texte"])
            if k == "BackgroundNormal":
                v = _s(_rgb(fond))
            elif k == "BackgroundAlternate":
                v = _s(_mix(fond, p["accent"], 0.35) if nom_sec == "Selection" else
                       _mix(fond, "#FFFFFF" if sombre else "#000000", 0.04))
            elif k == "ForegroundNormal":
                v = _s(_rgb(texte))
            elif k == "ForegroundInactive":
                v = _s(_rgb(p["doux"])) if nom_sec != "Selection" else _s(_mix(texte, fond, 0.3))
            elif k in ("DecorationFocus", "DecorationHover", "ForegroundActive"):
                v = _s(_rgb(p["accent"])) if nom_sec != "Selection" else _s(_rgb(texte))
            elif k == "ForegroundLink":
                v = _s(_rgb(p["lien"])) if nom_sec != "Selection" else _s(_rgb(texte))
        elif section == "WM":
            v = {"activeBackground": _s(_rgb(p["entete"])), "activeBlend": _s(_rgb(p["entete"])),
                 "activeForeground": _s(_rgb(p["texte"])), "inactiveBackground": _s(_rgb(p["fenetre"])),
                 "inactiveBlend": _s(_rgb(p["fenetre"])), "inactiveForeground": _s(_rgb(p["doux"]))}.get(k, v)
        out.append(f"{k}={v}")
    return "\n".join(out) + "\n"


def nom_fichier(theme, mode):
    return f"NounoursOS{theme['id'].capitalize()}{'Sombre' if mode == 'sombre' else 'Clair'}"


# --- Fonds d'écran -------------------------------------------------------------------------
W, H = 1920, 1080


def _svg(corps, fond="#000"):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">'
            f'<rect width="{W}" height="{H}" fill="{fond}"/>{corps}</svg>')


def fond_verre():
    rnd = random.Random(5)
    c = ['<defs><filter id="f" x="-50%" y="-50%" width="200%" height="200%"><feGaussianBlur stdDeviation="90"/></filter>'
         '<linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#0B3A75"/>'
         '<stop offset="1" stop-color="#3FA0E8"/></linearGradient></defs>',
         f'<rect width="{W}" height="{H}" fill="url(#g)"/><g filter="url(#f)">']
    for col, x, y, r in (("#7FE3FF", 420, 820, 380), ("#3D7EDB", 1400, 300, 420), ("#B8F0FF", 1100, 900, 300),
                         ("#1BC6C9", 300, 250, 260), ("#9BB9FF", 1700, 900, 260)):
        c.append(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{col}" opacity="0.75"/>')
    c.append("</g>")
    for _ in range(14):                     # reflets vitrés
        x, w = rnd.uniform(-200, W), rnd.uniform(60, 220)
        c.append(f'<polygon points="{x},0 {x + w},0 {x + w - 500},{H} {x - 500},{H}" fill="#FFFFFF" '
                 f'opacity="{rnd.uniform(0.02, 0.07):.3f}"/>')
    c.append(f'<g opacity="0.12">{logo_groupe(W * 0.7 - 240, H * 0.28, 480, "blanc")}</g>')
    return _svg("".join(c))


def fond_neon():
    c = ['<defs><linearGradient id="ciel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#07051A"/>'
         '<stop offset="0.55" stop-color="#2A0B4A"/><stop offset="0.62" stop-color="#5C0F6B"/></linearGradient>'
         '<linearGradient id="soleil" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#FFE14D"/>'
         '<stop offset="1" stop-color="#FF2BD6"/></linearGradient>'
         '<filter id="lueur"><feGaussianBlur stdDeviation="6"/></filter></defs>',
         f'<rect width="{W}" height="{H}" fill="url(#ciel)"/>']
    rnd = random.Random(9)
    for _ in range(140):
        c.append(f'<circle cx="{rnd.uniform(0, W):.0f}" cy="{rnd.uniform(0, H * 0.5):.0f}" r="{rnd.uniform(0.6, 1.8):.1f}" '
                 f'fill="#FFFFFF" opacity="{rnd.uniform(0.3, 0.9):.2f}"/>')
    sx, sy, r = W / 2, H * 0.6, 250
    c.append(f'<clipPath id="bandes">' + "".join(
        f'<rect x="0" y="{sy - r + i * 34}" width="{W}" height="{34 - (i - 7) * 3 if i > 7 else 34}"/>' for i in range(15))
        + "</clipPath>")
    c.append(f'<circle cx="{sx}" cy="{sy}" r="{r}" fill="url(#soleil)" clip-path="url(#bandes)"/>')
    horizon = H * 0.6
    c.append(f'<rect y="{horizon}" width="{W}" height="{H - horizon}" fill="#0B0620"/>')
    g = []
    for i in range(-24, 25):
        g.append(f'<line x1="{W / 2 + i * 40}" y1="{horizon}" x2="{W / 2 + i * 260}" y2="{H}"/>')
    y, pas = horizon, 6
    while y < H:
        g.append(f'<line x1="0" y1="{y:.1f}" x2="{W}" y2="{y:.1f}"/>')
        pas *= 1.28
        y += pas
    lignes = "".join(g)
    c.append(f'<g stroke="#22E5FF" stroke-width="7" opacity="0.35" filter="url(#lueur)">{lignes}</g>')
    c.append(f'<g stroke="#22E5FF" stroke-width="2" opacity="0.9">{lignes}</g>')
    c.append(f'<g opacity="0.16">{logo_groupe(W * 0.08, H * 0.1, 260, "blanc")}</g>')
    return _svg("".join(c))


def fond_retro():
    c = ['<defs><radialGradient id="g" cx="0.5" cy="0.35" r="0.9"><stop offset="0" stop-color="#9CC2E8"/>'
         '<stop offset="0.6" stop-color="#3C79B6"/><stop offset="1" stop-color="#1D3E66"/></radialGradient></defs>',
         f'<rect width="{W}" height="{H}" fill="url(#g)"/>']
    for i in range(9):                      # volutes façon « Air » de KDE 4
        y = 520 + i * 26
        amp = 160 - i * 10
        d = f"M -100 {y} C 500 {y - amp} 900 {y + amp} 1400 {y - amp / 2} S 2000 {y + 40} 2100 {y}"
        c.append(f'<path d="{d}" fill="none" stroke="#FFFFFF" stroke-width="{10 - i}" opacity="{0.05 + i * 0.025:.3f}"/>')
    c.append(f'<g opacity="0.18">{logo_groupe(W - 420, 90, 300, "blanc")}</g>')
    return _svg("".join(c))


def fond_papier():
    rnd = random.Random(3)
    c = ['<defs><filter id="grain"><feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="4"/>'
         '<feColorMatrix values="0 0 0 0 0.3  0 0 0 0 0.25  0 0 0 0 0.2  0 0 0 0.06 0"/></filter></defs>',
         f'<rect width="{W}" height="{H}" fill="#F1EBDF"/>']
    for i in range(7):                      # grands pliages doux
        x0 = rnd.uniform(-300, W)
        c.append(f'<polygon points="{x0},0 {x0 + rnd.uniform(300, 700)},0 {x0 + rnd.uniform(-400, 200)},{H} '
                 f'{x0 - rnd.uniform(400, 900)},{H}" fill="{"#E6DDCC" if i % 2 else "#F8F3EA"}" opacity="0.7"/>')
    c.append(f'<rect width="{W}" height="{H}" filter="url(#grain)"/>')
    c.append(f'<g opacity="0.85">{logo_groupe(W / 2 - 110, H / 2 - 140, 220, "couleur")}</g>')
    return _svg("".join(c))


def fond_foret():
    rnd = random.Random(11)
    c = ['<defs><linearGradient id="ciel" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F3E9C8"/>'
         '<stop offset="1" stop-color="#B9D7BE"/></linearGradient></defs>',
         f'<rect width="{W}" height="{H}" fill="url(#ciel)"/>',
         f'<circle cx="{W * 0.72}" cy="{H * 0.3}" r="110" fill="#FFF3D1" opacity="0.9"/>']
    couches = ["#9CC3A1", "#78AA82", "#558E63", "#3A7049", "#244F33", "#153523"]
    for n, col in enumerate(couches):
        base = H * (0.42 + n * 0.1)
        pts = [f"0,{H}"]
        x = -40
        while x < W + 80:                  # sapins en triangles
            h = rnd.uniform(60, 150) * (1 + n * 0.25)
            w = rnd.uniform(40, 90) * (1 + n * 0.2)
            pts += [f"{x:.0f},{base:.0f}", f"{x + w / 2:.0f},{base - h:.0f}", f"{x + w:.0f},{base:.0f}"]
            x += w * rnd.uniform(0.55, 0.9)
        pts.append(f"{W},{H}")
        c.append(f'<polygon points="{" ".join(pts)}" fill="{col}"/>')
        c.append(f'<rect y="{base:.0f}" width="{W}" height="{H - base:.0f}" fill="{col}"/>')
        if n < 3:                           # brume
            c.append(f'<rect y="{base - 40:.0f}" width="{W}" height="90" fill="#FFFFFF" opacity="0.18"/>')
    return _svg("".join(c))


def fond_contraste(mode):
    fond, logo = ("#000000", "blanc") if mode == "sombre" else ("#FFFFFF", "couleur")
    return _svg(f'{logo_groupe(W / 2 - 150, H / 2 - 170, 300, logo)}', fond)


def _crete(graine, y0, amp, freqs, pas=24):
    """Ligne de crête lisse (somme de sinus) : liste de points (x, y) sur toute la largeur."""
    rnd = random.Random(graine)
    ondes = [(rnd.uniform(0, 6.28), f, amp / (k + 1) ** 1.1) for k, f in enumerate(freqs)]
    pts = []
    for x in range(-pas, W + 2 * pas, pas):
        y = y0 + sum(a * math.sin(x / W * f * 6.28 + ph) for ph, f, a in ondes)
        pts.append((x, y))
    return pts


def _chemin_lisse(pts, bas):
    """Chemin fermé passant par les points (courbes de Catmull-Rom), refermé vers le bas à la hauteur bas."""
    d = [f"M{pts[0][0]:.0f} {bas:.0f} L{pts[0][0]:.0f} {pts[0][1]:.1f}"]
    for i in range(len(pts) - 1):
        p0, p1, p2 = pts[max(0, i - 1)], pts[i], pts[i + 1]
        p3 = pts[min(len(pts) - 1, i + 2)]
        c1 = (p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6)
        c2 = (p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6)
        d.append(f"C{c1[0]:.1f} {c1[1]:.1f} {c2[0]:.1f} {c2[1]:.1f} {p2[0]:.1f} {p2[1]:.1f}")
    d.append(f"L{pts[-1][0]:.0f} {bas:.0f} Z")
    return " ".join(d)


def fond_mac(mode="clair"):
    """Baie au coucher du soleil (dessin original, dans l'esprit des paysages des Mac) : ciel doré, chaînes de
    montagnes dans la brume, mer qui reflète le soleil et gros rochers au premier plan. Le soir : la même baie
    à l'heure bleue, sous la lune et les étoiles. Le haut reste uni pour la barre de menus transparente
    (texte sombre sur le ciel clair le jour, texte clair sur le ciel de nuit)."""
    nuit = mode == "sombre"
    hz = H * 0.585                                   # horizon
    sx, sy = W * 0.70, hz - H * 0.035                # soleil (ou lune)
    if nuit:
        ciel = [(0, "#0A1230"), (0.45, "#18245A"), (0.8, "#3A3C78"), (1, "#6A4F86")]
        astre, halo = "#F4F1FF", "#8E8CD8"
        monts = [("#4B4880", 0.55), ("#33335F", 0.75), ("#1E2142", 0.95)]
        mer = [(0, "#5D568F"), (0.25, "#2A2E5C"), (1, "#0B1028")]
        roche, arete = ("#0E1022", "#1D2142"), "#7F86C9"
    else:
        ciel = [(0, "#7FA3CE"), (0.42, "#B8C3D9"), (0.75, "#EFC9A2"), (1, "#F6A866")]
        astre, halo = "#FFF4D6", "#FFB867"
        monts = [("#B08C8E", 0.55), ("#8A6878", 0.78), ("#5A4258", 0.95)]
        mer = [(0, "#F2B27A"), (0.22, "#9C8A99"), (0.6, "#4B5D78"), (1, "#22303F")]
        roche, arete = ("#2B2026", "#4C3A3B"), "#F3B27A"
    stops = lambda l: "".join(f'<stop offset="{o}" stop-color="{c}"/>' for o, c in l)
    c = [f'<defs><linearGradient id="ciel" x1="0" y1="0" x2="0" y2="1">{stops(ciel)}</linearGradient>'
         f'<linearGradient id="mer" x1="0" y1="0" x2="0" y2="1">{stops(mer)}</linearGradient>'
         f'<radialGradient id="halo" cx="{sx}" cy="{sy}" r="{W * 0.42}" gradientUnits="userSpaceOnUse">'
         f'<stop offset="0" stop-color="{halo}" stop-opacity="{0.55 if nuit else 0.85}"/>'
         f'<stop offset="0.35" stop-color="{halo}" stop-opacity="{0.18 if nuit else 0.32}"/>'
         f'<stop offset="1" stop-color="{halo}" stop-opacity="0"/></radialGradient>'
         f'<linearGradient id="brume" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{halo}" '
         f'stop-opacity="0"/><stop offset="1" stop-color="{halo}" stop-opacity="{0.25 if nuit else 0.45}"/>'
         f'</linearGradient>'
         f'<linearGradient id="roche" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{roche[1]}"/>'
         f'<stop offset="0.5" stop-color="{roche[0]}"/></linearGradient>'
         f'<filter id="doux" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="2.2"/></filter>'
         '</defs>',
         f'<rect width="{W}" height="{H}" fill="url(#ciel)"/>',
         f'<rect width="{W}" height="{H}" fill="url(#halo)"/>']
    rnd = random.Random(7)
    if nuit:                                        # étoiles, plus nombreuses en haut
        for _ in range(260):
            x, y = rnd.uniform(0, W), (rnd.random() ** 1.6) * hz * 0.85
            c.append(f'<circle cx="{x:.0f}" cy="{y:.0f}" r="{rnd.uniform(0.5, 1.6):.1f}" fill="#fff" '
                     f'opacity="{rnd.uniform(0.25, 0.9):.2f}"/>')
        c.append(f'<circle cx="{sx}" cy="{sy - H * 0.16:.0f}" r="34" fill="{astre}"/>')
        c.append(f'<circle cx="{sx + 12}" cy="{sy - H * 0.16 - 8:.0f}" r="30" fill="#18245A" opacity="0.18"/>')
    else:
        c.append(f'<circle cx="{sx}" cy="{sy}" r="44" fill="{astre}"/>')
        c.append(f'<circle cx="{sx}" cy="{sy}" r="70" fill="{astre}" opacity="0.25"/>')
    # Trois chaînes de montagnes, de la plus lointaine (pâle, dans la brume) à la plus proche
    for k, (col, op) in enumerate(monts):
        y0 = hz - H * (0.12 - k * 0.035)
        crete = _crete(11 + k, y0, H * (0.05 + k * 0.012), (1.3 + k * 0.4, 3.1, 6.7, 13.0))
        # la chaîne s'abaisse vers le soleil pour le laisser se coucher dans un col
        crete = [(x, y + H * 0.07 * math.exp(-((x - sx) / (W * 0.16)) ** 2)) for x, y in crete]
        c.append(f'<path d="{_chemin_lisse(crete, hz + 2)}" fill="{col}" opacity="{op}"/>')
        c.append(f'<rect x="0" y="{y0 - H * 0.08:.0f}" width="{W}" height="{hz - y0 + H * 0.08 + 2:.0f}" '
                 f'fill="url(#brume)" opacity="{0.9 - k * 0.3:.2f}"/>')
    # Mer : dégradé, reflet de l'astre en traits horizontaux, vaguelettes
    c.append(f'<rect y="{hz:.0f}" width="{W}" height="{H - hz:.0f}" fill="url(#mer)"/>')
    for i in range(70):
        t = i / 70
        y = hz + 4 + (H - hz) * t ** 1.5 * 0.75
        largeur = 30 + 260 * t + rnd.uniform(-20, 40)
        x = sx + rnd.uniform(-1, 1) * (10 + 120 * t) - largeur / 2
        c.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{largeur:.0f}" height="{1.5 + 3 * t:.1f}" rx="2" '
                 f'fill="{astre}" opacity="{(0.55 if nuit else 0.75) * (1 - t) ** 1.2:.2f}"/>')
    for i in range(120):
        t = rnd.random()
        y = hz + 10 + (H - hz) * t ** 1.3 * 0.8
        x = rnd.uniform(-50, W)
        c.append(f'<rect x="{x:.0f}" y="{y:.0f}" width="{40 + 160 * t:.0f}" height="{1 + 2 * t:.1f}" rx="1" '
                 f'fill="#fff" opacity="{0.05 + 0.08 * (1 - t):.2f}"/>')
    # Rochers : formes arrondies sombres, arête éclairée du côté de l'astre, écume au pied
    rochers = [(0.06, 0.93, 0.20, 0.16), (0.25, 0.97, 0.13, 0.10), (0.36, 0.80, 0.06, 0.045),
               (0.52, 0.86, 0.08, 0.06), (0.63, 0.995, 0.17, 0.12), (0.80, 0.83, 0.07, 0.05),
               (0.92, 0.92, 0.14, 0.13), (0.45, 0.72, 0.035, 0.025), (0.74, 0.71, 0.03, 0.02)]
    for k, (fx, fy, fw, fh) in enumerate(rochers):
        bx, by, rw, rh = W * fx, H * fy, W * fw, H * fh
        n = 9
        pts = []
        for j in range(n + 1):
            a = math.pi * j / n
            r = 1 + rnd.uniform(-0.12, 0.10)
            pts.append((bx - math.cos(a) * rw / 2 * r, by - math.sin(a) * rh * r * (0.85 + 0.3 * math.sin(a * 2 + k))))
        d = _chemin_lisse(pts, by + 4)
        c.append(f'<ellipse cx="{bx:.0f}" cy="{by:.0f}" rx="{rw * 0.62:.0f}" ry="{rh * 0.12 + 3:.0f}" fill="#fff" '
                 f'opacity="{0.10 if nuit else 0.22}" filter="url(#doux)"/>')
        c.append(f'<path d="{d}" fill="url(#roche)"/>')
        cote = 1 if bx < sx else -1
        bord = [p for p in pts if (p[0] - bx) * cote > -rw * 0.05]
        if len(bord) > 2:
            arc = "M" + " L".join(f"{x:.0f} {y + 2:.0f}" for x, y in bord[:5] if True)
            c.append(f'<path d="{arc}" fill="none" stroke="{arete}" stroke-width="3" stroke-linecap="round" '
                     f'opacity="{0.35 if nuit else 0.55}" filter="url(#doux)"/>')
    return _svg("".join(c))


def fond_galet(mode="clair"):
    """Grandes formes douces qui se chevauchent sur un fond presque blanc, comme les fonds d'écran de One UI
    (dessin original) : bleu Samsung, ciel et pêche, bords nets et un léger relief. Le soir : mêmes formes en
    bleus profonds sur fond noir."""
    nuit = mode == "sombre"
    fond = ("#05060A", "#0B0E18") if nuit else ("#FFFFFF", "#EEF2F8")
    formes = ([("#123A8C", "#1E5FD0"), ("#0E2C66", "#2A4FA8"), ("#2B2160", "#5A3FA0"), ("#0D4A63", "#1C7E9E")]
              if nuit else
              [("#BFD6FF", "#6FA2FF"), ("#DCE9FF", "#A9C8FF"), ("#FFE3D3", "#FFC2A6"), ("#D8F2F4", "#9ED9E2")])
    c = [f'<defs><linearGradient id="fond" x1="0" y1="0" x2="0.6" y2="1"><stop offset="0" stop-color="{fond[0]}"/>'
         f'<stop offset="1" stop-color="{fond[1]}"/></linearGradient>'
         '<filter id="ombre" x="-20%" y="-20%" width="140%" height="140%"><feGaussianBlur stdDeviation="28"/></filter>']
    for i, (a, b) in enumerate(formes):
        c.append(f'<linearGradient id="f{i}" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="{a}"/>'
                 f'<stop offset="1" stop-color="{b}"/></linearGradient>')
    c.append('<linearGradient id="lumiere" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#fff" '
             f'stop-opacity="{0.35 if not nuit else 0.10}"/><stop offset="0.5" stop-color="#fff" stop-opacity="0"/>'
             '</linearGradient></defs>')
    c.append(f'<rect width="{W}" height="{H}" fill="url(#fond)"/>')
    # Quatre grands pétales arrondis qui partent du coin bas droit et s'enroulent les uns sur les autres
    petales = [
        (2, f"M{W * 0.30:.0f} {H + 40} C {W * 0.32:.0f} {H * 0.62:.0f} {W * 0.62:.0f} {H * 0.48:.0f} "
            f"{W + 40} {H * 0.52:.0f} L{W + 40} {H + 40} Z"),
        (1, f"M{W * 0.52:.0f} {-40} C {W * 0.50:.0f} {H * 0.30:.0f} {W * 0.70:.0f} {H * 0.62:.0f} "
            f"{W + 40} {H * 0.66:.0f} L{W + 40} {-40} Z"),
        (0, f"M{W * 0.58:.0f} {H + 40} C {W * 0.56:.0f} {H * 0.55:.0f} {W * 0.78:.0f} {H * 0.22:.0f} "
            f"{W + 40} {H * 0.16:.0f} L{W + 40} {H + 40} Z"),
        (3, f"M{W * 0.80:.0f} {H + 40} C {W * 0.80:.0f} {H * 0.80:.0f} {W * 0.90:.0f} {H * 0.66:.0f} "
            f"{W + 40} {H * 0.62:.0f} L{W + 40} {H + 40} Z"),
    ]
    for i, d in petales:
        c.append(f'<path d="{d}" fill="#000" opacity="{0.35 if nuit else 0.10}" filter="url(#ombre)" '
                 'transform="translate(-14 10)"/>')
        c.append(f'<path d="{d}" fill="url(#f{i})"/>')
        c.append(f'<path d="{d}" fill="url(#lumiere)"/>')
    return _svg("".join(c))


FONDS = {"galet": fond_galet, "mac": fond_mac, "verre": fond_verre, "neon": fond_neon, "retro": fond_retro, "papier": fond_papier, "foret": fond_foret,
         "contraste": lambda: fond_contraste("sombre")}


def rendre(svg, chemin, w, h):
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    subprocess.run(["rsvg-convert", "-w", str(w), "-h", str(h), f.name, "-o", chemin], check=True)
    os.unlink(f.name)


def paquet_fond(theme):
    d = os.path.join(SHARE, "wallpapers", f"NounoursOS-Theme-{theme['id'].capitalize()}")
    svg = FONDS[theme["id"]]()
    for w, h in ((1920, 1080), (3840, 2160)):
        rendre(svg, f"{d}/contents/images/{w}x{h}.png", w, h)
    rendre(svg, f"{d}/contents/screenshot.png", 400, 225)
    if theme.get("fond_sombre"):            # Plasma prend images_dark quand le schéma de couleurs est sombre
        svg = FONDS[theme["id"]]("sombre")
        for w, h in ((1920, 1080), (3840, 2160)):
            rendre(svg, f"{d}/contents/images_dark/{w}x{h}.png", w, h)
    with open(os.path.join(d, "metadata.json"), "w") as f:
        json.dump({"KPlugin": {"Authors": [{"Name": "NounoursCorp"}], "Id": os.path.basename(d),
                               "License": "CC-BY-SA-4.0", "Name": f"NounoursOS {theme['nom']}"}}, f, indent=4,
                  ensure_ascii=False)
    return d


# --- Aperçus (vignettes de Paramètres) -------------------------------------------------------
def apercu(theme, fond_png, palette):
    with open(fond_png, "rb") as f:
        img = base64.b64encode(f.read()).decode()
    p = palette
    rx = 0 if theme["id"] == "retro" else 6
    if theme.get("disposition") == "mac":
        return apercu_mac(img, p)
    if theme["id"] == "galet":
        return apercu_galet(img, p)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 320 200">'
           f'<image width="320" height="200" preserveAspectRatio="xMidYMid slice" xlink:href="data:image/png;base64,{img}"/>'
           f'<rect x="0" y="186" width="320" height="14" fill="{p["fenetre"]}" opacity="0.92"/>'
           + "".join(f'<rect x="{124 + i * 18}" y="189" width="12" height="8" rx="2" fill="{c}"/>'
                     for i, c in enumerate([p["accent"], p["doux"], p["doux"], p["doux"]]))
           + f'<g transform="translate(46 34)"><rect width="200" height="128" rx="{rx}" fill="{p["fenetre"]}" '
             f'stroke="#000" stroke-opacity="0.25"/>'
             f'<path d="M{rx} 0h{200 - 2 * rx}a{rx} {rx} 0 0 1 {rx} {rx}v16H0v-{16 - rx}a{rx} {rx} 0 0 1 {rx}-{rx}z" '
             f'fill="{p["entete"]}"/>'
             f'<circle cx="182" cy="11" r="4" fill="{p["accent"]}"/>'
             f'<rect x="10" y="28" width="52" height="90" rx="4" fill="{p["bouton"]}"/>'
             f'<rect x="70" y="28" width="120" height="90" rx="4" fill="{p["vue"]}"/>'
             f'<rect x="80" y="38" width="80" height="7" rx="3" fill="{p["texte"]}" opacity="0.8"/>'
             f'<rect x="80" y="52" width="100" height="5" rx="2" fill="{p["doux"]}"/>'
             f'<rect x="80" y="62" width="90" height="5" rx="2" fill="{p["doux"]}"/>'
             f'<rect x="80" y="96" width="46" height="14" rx="4" fill="{p["accent"]}"/>'
             f'<rect x="16" y="36" width="40" height="8" rx="3" fill="{p["accent"]}" opacity="0.85"/></g></svg>')
    rendre(svg, os.path.join(SORTIE, "apercus", f"{theme['id']}.png"), 320, 200)


def apercu_mac(img, p):
    """Aperçu du thème Mac : barre de menus translucide, fenêtre aux feux tricolores, dock en verre."""
    feux = "".join(f'<circle cx="{10 + i * 9}" cy="8" r="3.2" fill="{c}"/>'
                   for i, c in enumerate(("#FF5F57", "#FEBC2E", "#28C840")))
    dock = "".join(f'<rect x="{104 + i * 17}" y="182" width="13" height="13" rx="3.6" fill="{c}"/>'
                   + (f'<circle cx="{110.5 + i * 17}" cy="197.5" r="0.9" fill="#1D1D1F" opacity="0.8"/>' if i in (0, 2) else "")
                   for i, c in enumerate(("#3E8BF5", "#8E8E93", "#5AC8FA", "#FF9F0A", "#34C759", "#AF52DE")))
    dock += ('<rect x="207.5" y="183" width="0.6" height="12" fill="#1D1D1F" opacity="0.3"/>'
             '<rect x="211" y="182" width="13" height="13" rx="3.6" fill="#7BB6F0"/>'
             '<rect x="228" y="182" width="13" height="13" rx="3.6" fill="#D8D8DC"/>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 320 200">'
           f'<image width="320" height="200" preserveAspectRatio="xMidYMid slice" xlink:href="data:image/png;base64,{img}"/>'
           # barre de menus transparente : ourson, nom de l'appli en gras, menus ; à droite l'heure
           f'<rect x="8" y="3" width="6" height="5" rx="1.5" fill="#1D1D1F" opacity="0.85"/>'
           f'<rect x="20" y="3.5" width="16" height="3.4" rx="1.5" fill="#1D1D1F" opacity="0.9"/>'
           f'<rect x="42" y="4" width="12" height="2.6" rx="1.3" fill="#1D1D1F" opacity="0.6"/>'
           f'<rect x="58" y="4" width="12" height="2.6" rx="1.3" fill="#1D1D1F" opacity="0.6"/>'
           f'<rect x="270" y="4" width="42" height="2.8" rx="1.4" fill="#1D1D1F" opacity="0.75"/>'
           # calendrier et horloge à aiguilles sur le bureau
           f'<rect x="8" y="16" width="34" height="34" rx="5" fill="#FFFFFF"/>'
           f'<rect x="12" y="20" width="12" height="3" rx="1.2" fill="#FF3B30"/>'
           + "".join(f'<rect x="{12 + (k % 7) * 4}" y="{27 + (k // 7) * 4.5}" width="2.4" height="2" rx="0.6" '
                     f'fill="{"#FF3B30" if k == 16 else "#1D1D1F"}" opacity="{1 if k == 16 else 0.6}"/>'
                     for k in range(28))
           + f'<rect x="46" y="16" width="34" height="34" rx="5" fill="#FFFFFF" opacity="0.35"/>'
             f'<circle cx="63" cy="33" r="14" fill="#FFFFFF"/>'
             f'<path d="M63 33 L57 29 M63 33 L66 23" stroke="#1D1D1F" stroke-width="1.6" stroke-linecap="round"/>'
             f'<path d="M63 33 L70 39" stroke="#FF9500" stroke-width="0.7"/>'
           f'<g transform="translate(92 34)"><rect width="216" height="136" rx="9" fill="{p["fenetre"]}" '
           f'stroke="#000" stroke-opacity="0.18"/>'
           f'<path d="M9 0h198a9 9 0 0 1 9 9v7H0V9a9 9 0 0 1 9-9z" fill="{p["entete"]}"/>{feux}'
           f'<rect x="0" y="16" width="56" height="120" fill="{p["fenetre"]}"/>'
           f'<path d="M56 16h160v111a9 9 0 0 1-9 9H56z" fill="{p["vue"]}"/>'
           f'<rect x="8" y="26" width="40" height="8" rx="3" fill="{p["accent"]}" opacity="0.9"/>'
           + "".join(f'<rect x="8" y="{42 + k * 12}" width="{30 - k * 3}" height="5" rx="2" fill="{p["doux"]}"/>'
                     for k in range(4))
           + f'<rect x="68" y="28" width="90" height="8" rx="3" fill="{p["texte"]}" opacity="0.8"/>'
             f'<rect x="68" y="44" width="130" height="5" rx="2" fill="{p["doux"]}"/>'
             f'<rect x="68" y="54" width="110" height="5" rx="2" fill="{p["doux"]}"/>'
             f'<rect x="150" y="110" width="52" height="15" rx="5" fill="{p["accent"]}"/></g>'
           f'<rect x="99" y="178" width="147" height="22" rx="7" fill="#FFFFFF" opacity="0.38" stroke="#FFFFFF" '
           f'stroke-opacity="0.6"/>{dock}</svg>')
    rendre(svg, os.path.join(SORTIE, "apercus", "mac.png"), 320, 200)


def apercu_galet(img, p):
    """Aperçu du thème Galet : grande fenêtre très arrondie au titre gras, cartes blanches, barre en pilule sur
    toute la largeur (menu et applications à gauche, volet rapide et heure à droite)."""
    icones = "".join(f'<rect x="{30 + i * 16}" y="180" width="12" height="12" rx="6" fill="{c}"/>'
                     for i, c in enumerate(("#5468F0", "#2EC4B6", "#F59E0B", "#8B5CF6", "#EF5DA8")))
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" viewBox="0 0 320 200">'
           f'<image width="320" height="200" preserveAspectRatio="xMidYMid slice" xlink:href="data:image/png;base64,{img}"/>'
           f'<g transform="translate(50 14)"><rect width="220" height="146" rx="16" fill="{p["fenetre"]}" '
           f'stroke="#000" stroke-opacity="0.10"/>'
           f'<rect x="14" y="16" width="70" height="10" rx="5" fill="{p["texte"]}" opacity="0.85"/>'
           f'<circle cx="182" cy="14" r="3" fill="{p["doux"]}"/><circle cx="194" cy="14" r="3" fill="{p["doux"]}"/>'
           f'<circle cx="206" cy="14" r="3" fill="{p["doux"]}"/>'
           f'<rect x="12" y="36" width="196" height="40" rx="14" fill="{p["vue"]}"/>'
           f'<circle cx="32" cy="56" r="9" fill="{p["accent"]}"/>'
           f'<rect x="48" y="49" width="70" height="6" rx="3" fill="{p["texte"]}" opacity="0.8"/>'
           f'<rect x="48" y="59" width="100" height="5" rx="2.5" fill="{p["doux"]}"/>'
           f'<rect x="176" y="50" width="22" height="12" rx="6" fill="{p["accent"]}"/>'
           f'<rect x="12" y="84" width="95" height="52" rx="14" fill="{p["vue"]}"/>'
           f'<rect x="113" y="84" width="95" height="52" rx="14" fill="{p["accent"]}"/>'
           f'<rect x="22" y="96" width="40" height="6" rx="3" fill="{p["texte"]}" opacity="0.8"/>'
           f'<rect x="123" y="96" width="40" height="6" rx="3" fill="#fff"/>'
           f'<rect x="22" y="118" width="70" height="8" rx="4" fill="{p["doux"]}" opacity="0.5"/></g>'
           f'<rect x="6" y="172" width="308" height="26" rx="13" fill="{p["fenetre"]}" opacity="0.94"/>'
           f'<circle cx="19" cy="185" r="5" fill="{p["texte"]}" opacity="0.7"/>{icones}'
           f'<rect x="34" y="194" width="6" height="2" rx="1" fill="{p["accent"]}"/>'
           f'<rect x="236" y="179" width="20" height="12" rx="6" fill="{p["texte"]}" opacity="0.15"/>'
           f'<rect x="276" y="178" width="28" height="5" rx="2.5" fill="{p["texte"]}" opacity="0.8"/>'
           f'<rect x="279" y="187" width="22" height="4" rx="2" fill="{p["doux"]}"/></svg>')
    rendre(svg, os.path.join(SORTIE, "apercus", "galet.png"), 320, 200)


ORIGAMI = {"fenetre": "#F6EFE6", "vue": "#FFFBF6", "bouton": "#FBF5EE", "entete": "#EDE2D4", "texte": "#2A1F33",
           "doux": "#7D6E86", "accent": "#D98A3F", "lien": "#A0622A", "selection_texte": "#FFFFFF"}


def generer():
    cs = os.path.join(SHARE, "color-schemes")
    index = []
    for t in THEMES:
        entree = {k: t[k] for k in ("id", "nom", "desc", "modes", "style", "deco", "icones", "pointeur", "sons",
                                     "police", "effets")}
        for cle in ("plasma", "disposition", "boutons"):
            if t.get(cle):
                entree[cle] = t[cle]
        entree["teintes"] = bool(t.get("teintes"))
        if t["id"] == "origami":
            entree["couleurs"] = None          # NounoursOS<Teinte><Mode> (make-themes.py)
            entree["fond"] = None              # fond de la teinte
            apercu(t, os.path.join(SHARE, "wallpapers", "NounoursOS", "contents", "screenshot.png")
                   if os.path.exists(os.path.join(SHARE, "wallpapers", "NounoursOS", "contents", "screenshot.png"))
                   else os.path.join(SHARE, "wallpapers", "NounoursOS", "contents", "images", "1920x1080.png"), ORIGAMI)
        else:
            entree["couleurs"] = {}
            for mode in t["modes"]:
                with open(os.path.join(cs, nom_fichier(t, mode) + ".colors"), "w", encoding="utf-8") as f:
                    f.write(schema(t, mode))
                entree["couleurs"][mode] = nom_fichier(t, mode)
            d = paquet_fond(t)
            entree["fond"] = "/usr/share/wallpapers/" + os.path.basename(d)
            apercu(t, os.path.join(d, "contents", "screenshot.png"), t["palettes"][t["modes"][0]])
            entree["accent"] = {m: t["palettes"][m]["accent"] for m in t["modes"]}
            # Les applications NounoursOS (Paramètres…) reprennent ces couleurs quand le thème a son propre style
            entree["palettes"] = t["palettes"]
        index.append(entree)
    os.makedirs(SORTIE, exist_ok=True)
    with open(os.path.join(SORTIE, "themes.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=2, ensure_ascii=False)
    print(f"{len(THEMES)} thèmes : {SORTIE}")


if __name__ == "__main__":
    generer()
