#!/usr/bin/env python3
"""Pointeurs NounoursOS : un pack par thème, chacun avec son propre dessin.

  NounoursOS            Origami   flèche prune à liseré blanc, touches de miel, anneau de miel
  NounoursOS-Verre      Verre     flèche arrondie en verre dépoli, reflet, anneau bleu sur disque givré
  NounoursOS-Neon       Néon      dard sombre cerné de magenta lumineux, double anneau magenta et cyan
  NounoursOS-Papier     Papier    flèche à l'encre tracée à la main, ombre portée nette, points qui tournent
  NounoursOS-Foret      Forêt     flèche vert sapin à nervure de feuille, trois feuilles qui tournent
  NounoursOS-Retro      Rétro     pixels noirs et blancs comme sur les vieux PC, sablier qui s'écoule
  NounoursOS-Contraste  Contraste noir à bord blanc épais, jaune vif, sans ombre ni transparence
  NounoursOS-Mac        Mac       flèche noire effilée cerclée de blanc, roue de couleurs qui tourne

Génère /usr/share/icons/<pack>/ (toutes les tailles usuelles et les alias attendus par Qt, GTK, Firefox…).
L'encodeur Xcursor est écrit ici : pas besoin de xcursorgen.
Usage : python3 iso/assets/curseur.py [pack…]   (rsvg-convert et Pillow requis)
"""
import io
import math
import os
import struct
import subprocess
import sys
import tempfile

from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
ICONS = os.path.join(ICI, "..", "desktop", "includes.chroot", "usr", "share", "icons")
TAILLES = (24, 32, 48, 64, 96)        # tailles nominales (la grille de dessin fait 32 unités)

OMBRE_DOUCE = ('<filter id="o" x="-30%" y="-30%" width="160%" height="160%">'
               '<feDropShadow dx="0" dy="0.8" stdDeviation="0.9" flood-color="#000" flood-opacity="0.45"/></filter>')

# --- Flèches (chemin, point chaud, décor intérieur) ---------------------------------------------------
FLECHE_CLASSIQUE = "M5.5 3.5 L5.5 24.5 L10.6 19.6 L14.2 27.6 L17.7 26.1 L14.2 18.3 L21.3 18.3 Z"
FLECHES = {
    "classique": (FLECHE_CLASSIQUE, (5.5, 3.5), lambda s: f'<path d="M7.4 8.4 L7.4 19.3 L10.9 15.9 Z" '
                                                       f'fill="{s["accent2"]}" opacity="0.9"/>'),
    "dard": ("M6 3.5 L6 26 L11.8 20.9 L22.2 19.8 Z", (6, 3.5),
             lambda s: f'<path d="M8.1 9.2 L8.1 21" stroke="{s["accent2"]}" stroke-width="1.2" '
                       f'stroke-linecap="round" opacity="0.95"/>'),
    "goutte": ("M6.4 5.2 C6.4 3.6 7.9 3 9 3.9 L21.6 15.1 C22.7 16.1 22.1 17.8 20.6 17.8 L14.7 17.9 "
               "L11.2 23.9 C10.4 25.2 8.4 24.8 8.2 23.3 Z", (7, 4.6),
               lambda s: f'<path d="M8.6 6.8 L8.8 18.6" stroke="#fff" stroke-width="1.3" stroke-linecap="round" '
                         f'opacity="0.85"/><path d="M10.4 7.6 L17.4 13.9" stroke="#fff" stroke-width="0.9" '
                         f'stroke-linecap="round" opacity="0.5"/>'),
    "encre": ("M5.5 3.5 Q5.9 14 5.7 24.4 Q8.1 22.1 10.6 19.7 Q12.5 23.8 14.3 27.5 Q16 26.9 17.6 26.1 "
              "Q15.9 22.2 14.3 18.4 Q17.9 18.1 21.2 18.4 Q13.5 10.8 5.5 3.5 Z", (5.5, 3.5),
              lambda s: f'<path d="M7.6 10.5 L9.3 9.6 M7.6 13.6 L11.4 11.5 M7.6 16.7 L12.4 14.1 M7.8 19.6 L10.2 18.2" '
                        f'stroke="{s["accent"]}" stroke-width="0.9" stroke-linecap="round"/>'),
    "feuille": (FLECHE_CLASSIQUE, (5.5, 3.5),
                lambda s: f'<path d="M7.2 7.4 Q8.6 13 8.4 19.4" fill="none" stroke="{s["accent2"]}" '
                          f'stroke-width="1.1" stroke-linecap="round"/><path d="M7.9 11.6 L10.3 11.4 M8.3 15.2 '
                          f'L11.6 14.7" stroke="{s["accent2"]}" stroke-width="0.9" stroke-linecap="round"/>'),
    "nue": (FLECHE_CLASSIQUE, (5.5, 3.5), lambda s: ""),
    "effilee": ("M6 3.2 L6 23.6 L10.6 19.2 L13.6 26.2 L16.6 24.9 L13.7 18 L20.2 18 Z", (6, 3.2), lambda s: ""),
}


# --- Animations d'attente ------------------------------------------------------------------------------
def _arc(cx, cy, r, a0, longueur):
    a1 = a0 + longueur
    x0, y0 = cx + r * math.cos(a0), cy + r * math.sin(a0)
    x1, y1 = cx + r * math.cos(a1), cy + r * math.sin(a1)
    grand = 1 if longueur > math.pi else 0
    return f"M{x0:.2f} {y0:.2f} A{r} {r} 0 {grand} 1 {x1:.2f} {y1:.2f}"


def attente_anneau(s, i, n, cx=16, cy=16, r=8.5, ep=3.4):
    a0 = 2 * math.pi * i / n - math.pi / 2
    return (f'<circle cx="{cx}" cy="{cy}" r="{r + ep / 2 + 1.3}" fill="{s["trait"]}"/>'
            f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{s["fond"]}" stroke-width="{ep}"/>'
            f'<path d="{_arc(cx, cy, r, a0, math.pi * 1.25)}" fill="none" stroke="{s["accent2"]}" '
            f'stroke-width="{ep}" stroke-linecap="round"/>')


def attente_neon(s, i, n):
    a0 = 2 * math.pi * i / n - math.pi / 2
    return (f'<circle cx="16" cy="16" r="11" fill="{s["fond"]}"/>'
            f'<path d="{_arc(16, 16, 8.5, a0, math.pi * 0.8)}" fill="none" stroke="{s["trait"]}" stroke-width="2.6" '
            f'stroke-linecap="round"/>'
            f'<path d="{_arc(16, 16, 8.5, a0 + math.pi, math.pi * 0.8)}" fill="none" stroke="{s["accent2"]}" '
            f'stroke-width="2.6" stroke-linecap="round"/>'
            f'<path d="{_arc(16, 16, 4.6, -a0 * 1.5, math.pi * 1.1)}" fill="none" stroke="{s["accent2"]}" '
            f'stroke-width="1.4" stroke-linecap="round" opacity="0.8"/>')


def attente_verre(s, i, n):
    a0 = 2 * math.pi * i / n - math.pi / 2
    return (f'<circle cx="16" cy="16" r="11.2" fill="#fff" fill-opacity="0.62" stroke="{s["trait"]}" '
            f'stroke-width="1.1"/><circle cx="16" cy="16" r="8" fill="none" stroke="{s["trait"]}" '
            f'stroke-width="2.6" opacity="0.22"/>'
            f'<path d="{_arc(16, 16, 8, a0, math.pi * 0.9)}" fill="none" stroke="{s["trait"]}" stroke-width="2.6" '
            f'stroke-linecap="round"/><path d="M9.6 9.4 A9 9 0 0 1 16 6.6" fill="none" stroke="#fff" '
            f'stroke-width="1.2" stroke-linecap="round" opacity="0.9"/>')


def attente_points(s, i, n):
    out = f'<circle cx="16" cy="16" r="12" fill="{s["fond"]}" stroke="{s["trait"]}" stroke-width="1.3"/>'
    for k in range(8):
        a = 2 * math.pi * k / 8 - math.pi / 2
        age = (i * 8 // n - k) % 8                      # 0 = point le plus récent
        op = max(0.15, 1 - age * 0.14)
        out += (f'<circle cx="{16 + 7.4 * math.cos(a):.2f}" cy="{16 + 7.4 * math.sin(a):.2f}" '
                f'r="{1.9 if age == 0 else 1.55}" fill="{s["trait"] if age else s["accent"]}" opacity="{op:.2f}"/>')
    return out


def attente_feuilles(s, i, n):
    out = f'<circle cx="16" cy="16" r="11.6" fill="{s["trait"]}"/>'
    for k in range(3):
        a = 360 * i / n + 120 * k
        out += (f'<g transform="rotate({a:.1f} 16 16)"><path d="M16 5.6 C19.4 8 19.4 11.6 16 14 '
                f'C12.6 11.6 12.6 8 16 5.6 Z" fill="{s["fond"] if k else s["accent"]}"/>'
                f'<path d="M16 6.8 L16 13" stroke="{s["accent2"]}" stroke-width="0.7"/></g>')
    return out + f'<circle cx="16" cy="16" r="1.6" fill="{s["accent"]}"/>'


def attente_sablier(s, i, n):
    haut = 1 - i / (n - 1)                              # sable restant en haut
    yh = 8 + (14.5 - 8) * (1 - haut)
    yb = 24 - 6.5 * (1 - haut)
    return (f'<path d="M9 5h14M9 27h14" stroke="{s["fond"]}" stroke-width="2.6" stroke-linecap="square"/>'
            f'<path d="M10.5 6.5h11c0 4.5-3.5 6.5-4.2 9.5c.7 3 4.2 5 4.2 9.5h-11c0-4.5 3.5-6.5 4.2-9.5'
            f'c-.7-3-4.2-5-4.2-9.5z" fill="{s["trait"]}" stroke="{s["fond"]}" stroke-width="1.6"/>'
            f'<path d="M{12 + (yh - 8) * 0.3:.2f} {yh:.2f}h{8 - (yh - 8) * 0.6:.2f}L16 15.6z" fill="{s["accent2"]}"/>'
            f'<path d="M12 24.4h8L16 {yb:.2f}z" fill="{s["accent2"]}"/>'
            + (f'<path d="M16 16v7" stroke="{s["accent2"]}" stroke-width="1"/>' if 0 < i < n - 1 else ""))


def attente_roue(s, i, n):
    """Disque de couleurs vives qui tourne (dégradé par secteurs, liseré sombre, reflet doux au centre)."""
    couleurs = ["#FF3B30", "#FF9500", "#FFCC00", "#34C759", "#5AC8FA", "#007AFF", "#5856D6", "#AF52DE",
                "#FF2D55"]
    k = len(couleurs)
    out = f'<circle cx="16" cy="16" r="11.4" fill="{s["trait"]}"/>'
    for j, c in enumerate(couleurs):
        a0 = 2 * math.pi * j / k + 2 * math.pi * i / n
        a1 = a0 + 2 * math.pi / k + 0.02
        x0, y0 = 16 + 10.4 * math.cos(a0), 16 + 10.4 * math.sin(a0)
        x1, y1 = 16 + 10.4 * math.cos(a1), 16 + 10.4 * math.sin(a1)
        out += f'<path d="M16 16 L{x0:.2f} {y0:.2f} A10.4 10.4 0 0 1 {x1:.2f} {y1:.2f} Z" fill="{c}"/>'
    return (out + '<circle cx="16" cy="16" r="10.4" fill="none" stroke="#000" stroke-opacity="0.25" '
            'stroke-width="0.8"/><circle cx="16" cy="13" r="6.5" fill="#fff" opacity="0.18"/>')


# --- Packs ---------------------------------------------------------------------------------------------
PACKS = {
    "NounoursOS": {
        "nom": "NounoursOS", "desc": "Origami : flèche prune et miel",
        "fond": "#2A1B3D", "trait": "#FFFFFF", "ep": 1.6, "accent": "#D98A3F", "accent2": "#F5B862",
        "fleche": "classique", "attente": attente_anneau, "filtre": OMBRE_DOUCE},
    "NounoursOS-Verre": {
        "nom": "NounoursOS Verre", "desc": "Verre dépoli, reflet et anneau bleu",
        "fond": "#FFFFFF", "opacite": 0.66, "trait": "#2E7DD7", "ep": 1.25, "accent": "#2E7DD7",
        "accent2": "#7CBBF7", "main_inverse": True, "fleche": "goutte", "attente": attente_verre,
        "filtre": ('<filter id="o" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="0" dy="1" '
                   'stdDeviation="1.3" flood-color="#0B2540" flood-opacity="0.38"/></filter>')},
    "NounoursOS-Neon": {
        "nom": "NounoursOS Néon", "desc": "Dard sombre cerné de magenta lumineux",
        "fond": "#0A0818", "trait": "#FF2BD6", "ep": 1.5, "accent": "#FF2BD6", "accent2": "#22E5FF",
        "main_inverse": True, "fleche": "dard", "attente": attente_neon,
        "filtre": ('<filter id="o" x="-40%" y="-40%" width="180%" height="180%"><feGaussianBlur '
                   'in="SourceGraphic" stdDeviation="1.15" result="b"/><feMerge><feMergeNode in="b"/>'
                   '<feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>')},
    "NounoursOS-Papier": {
        "nom": "NounoursOS Papier", "desc": "Flèche à l'encre, ombre portée nette",
        "fond": "#FBF8F2", "trait": "#2B2A28", "ep": 1.35, "accent": "#3C6E71", "accent2": "#7FB3B6",
        "fleche": "encre", "attente": attente_points, "main_inverse": True,
        "filtre": ('<filter id="o" x="-30%" y="-30%" width="160%" height="160%"><feDropShadow dx="1.3" dy="1.3" '
                   'stdDeviation="0" flood-color="#2B2A28" flood-opacity="0.28"/></filter>')},
    "NounoursOS-Foret": {
        "nom": "NounoursOS Forêt", "desc": "Vert sapin, nervure de feuille, feuilles qui tournent",
        "fond": "#1F3B26", "trait": "#F1EBD8", "ep": 1.6, "accent": "#6CC06A", "accent2": "#A9D98F",
        "fleche": "feuille", "attente": attente_feuilles, "filtre": OMBRE_DOUCE},
    "NounoursOS-Retro": {
        "nom": "NounoursOS Rétro", "desc": "Pixels noirs et blancs, sablier qui s'écoule",
        "fond": "#000000", "trait": "#FFFFFF", "ep": 1.7, "accent": "#3C79B6", "accent2": "#E0B030",
        "fleche": "nue", "attente": attente_sablier, "filtre": "", "pixel": True},
    "NounoursOS-Contraste": {
        "nom": "NounoursOS Contraste élevé", "desc": "Noir à bord blanc épais, jaune vif",
        "fond": "#000000", "trait": "#FFFFFF", "ep": 2.5, "accent": "#FFD400", "accent2": "#FFD400",
        "main_inverse": True, "fleche": "nue", "attente": attente_anneau, "filtre": ""},
    "NounoursOS-Mac": {
        "nom": "NounoursOS Mac", "desc": "Flèche noire effilée cerclée de blanc, roue de couleurs",
        "fond": "#000000", "trait": "#FFFFFF", "ep": 1.5, "accent": "#007AFF", "accent2": "#0A84FF",
        "fleche": "effilee", "attente": attente_roue, "filtre": OMBRE_DOUCE},
}


def formes(s):
    fond, trait, acc, acc2, ep = s["fond"], s["trait"], s["accent"], s["accent2"], s["ep"]
    op = f' fill-opacity="{s["opacite"]}"' if s.get("opacite") else ""
    contour = f'stroke="{trait}" stroke-width="{ep}" stroke-linejoin="round" stroke-linecap="round"'
    chemin, chaud, decor = FLECHES[s["fleche"]]
    fleche = f'<path d="{chemin}" fill="{fond}"{op} {contour}/>' + decor(s)
    filtre = s.get("filtre", "")

    def svg(corps):
        defs = f"<defs>{filtre}</defs>" if filtre else ""
        g = f'<g filter="url(#o)">{corps}</g>' if filtre else corps
        return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">{defs}{g}</svg>'

    # Main : blanche cernée de la couleur du pack (Origami…), ou l'inverse (Néon, Papier, Contraste)
    inverse = s.get("main_inverse", False)
    m_fond, m_trait = (fond, trait) if inverse else (trait, fond)
    m_op = op if inverse else ""

    def main(doigt=True, teinte=None):
        if doigt:
            d = ("M12.2 4.2c1.2 0 2 .9 2 2v7.6l.2-.1c.9-.6 2.2-.3 2.7.6c.9-.5 2.1-.2 2.6.7c.9-.4 2-.1 2.5.8"
                 "l.2.4c.6 1.1.9 2.4.9 3.7v2.9c0 3.8-3.1 6.9-6.9 6.9h-1.6c-2.2 0-4.3-1.1-5.6-2.9l-4-5.6"
                 "c-.7-1-.5-2.3.5-3c.9-.6 2.1-.5 2.8.3l1.6 1.8V6.2c0-1.1.9-2 2.1-2z")
        else:
            d = ("M8.6 10.8c0-1.1.9-1.9 2-1.9s2 .8 2 1.9V9.2c0-1.1.9-2 2-2s2 .9 2 2v.4c.1-1 .9-1.7 1.9-1.7"
                 "c1.1 0 2 .9 2 2v.6c.2-.9 1-1.5 1.9-1.5c1.1 0 1.9.9 1.9 1.9v8.4c0 4.2-3.4 7.6-7.6 7.6h-1.5"
                 "c-2.4 0-4.6-1.2-6-3.2l-2.6-3.9c-.6-.9-.4-2.1.5-2.7c.9-.6 2-.4 2.6.4l.9 1.2z")
        return (f'<path d="{d}" fill="{teinte or m_fond}"{m_op} stroke="{m_trait}" stroke-width="{max(1.4, ep - 0.1)}" '
                f'stroke-linejoin="round"/>')

    def badge(symbole, couleur=None):
        return (fleche + f'<circle cx="23.5" cy="23.5" r="6.4" fill="{couleur or acc}" stroke="{trait}" '
                f'stroke-width="1.4"/>' + symbole.replace("#BADGE", "#fff" if not s.get("pixel") else "#fff"))

    def double_fleche(angle):
        return (f'<g transform="rotate({angle} 16 16)"><path d="M16 3.5 L22 10 L18.2 10 L18.2 22 L22 22 L16 28.5 '
                f'L10 22 L13.8 22 L13.8 10 L10 10 Z" fill="{fond}"{op} {contour}/></g>')

    def croix():
        bras = "".join(f'<g transform="rotate({a} 16 16)"><path d="M16 2.8 L20.6 7.8 L17.6 7.8 L17.6 14.4 '
                       f'L14.4 14.4 L14.4 7.8 L11.4 7.8 Z" fill="{fond}"{op} {contour}/></g>' for a in (0, 90, 180, 270))
        return bras + f'<circle cx="16" cy="16" r="2.6" fill="{acc2}" stroke="{fond}" stroke-width="1.2"/>'

    texte_d = ("M11 5h3.4c.7 0 1.2.3 1.6.8c.4-.5.9-.8 1.6-.8H21M11 27h3.4c.7 0 1.2-.3 1.6-.8"
               "c.4.5.9.8 1.6.8H21M16 6v20M13.2 16h5.6")
    fin_trait = "#fff" if s.get("opacite") else trait
    loupe = (f'<circle cx="13.5" cy="13.5" r="8" fill="{trait if not inverse else fond}"{m_op} stroke="{fond if not inverse else trait}" '
             f'stroke-width="2.2"/><path d="M19.6 19.6l7 7" stroke="{fond if not inverse else trait}" stroke-width="3.4" '
             f'stroke-linecap="round"/>')
    attente = s["attente"]
    return {
        "default": (svg(fleche), chaud),
        "pointer": (svg(main()), (12.2, 4.4)),
        "grab": (svg(main(False)), (16, 14)),
        "grabbing": (svg(main(False, acc2 if inverse else None).replace('fill="#FFFFFF"', 'fill="#F3E6D8"')), (16, 14)),
        "text": (svg(f'<path d="{texte_d}" fill="none" stroke="{fin_trait if s.get("opacite") else trait}" '
                     f'stroke-width="{2.4 + ep}" stroke-linecap="round" stroke-linejoin="round"/>'
                     f'<path d="{texte_d}" fill="none" stroke="{fond if not s.get("opacite") else trait}" '
                     f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>'), (16, 16)),
        "crosshair": (svg(f'<path d="M16 4v9M16 19v9M4 16h9M19 16h9" stroke="{trait}" stroke-width="{2.6 + ep}" '
                          f'stroke-linecap="round"/><path d="M16 4v9M16 19v9M4 16h9M19 16h9" stroke="{fond if not s.get("opacite") else "#fff"}" '
                          f'stroke-width="1.8" stroke-linecap="round"/><circle cx="16" cy="16" r="1.4" '
                          f'fill="{acc}"/>'), (16, 16)),
        "not-allowed": (svg(badge('<path d="M20.4 26.6l6.2-6.2" stroke="#BADGE" stroke-width="2" stroke-linecap="round"/>'
                                  '<circle cx="23.5" cy="23.5" r="3.6" fill="none" stroke="#BADGE" stroke-width="1.8"/>',
                                  "#D9534F")), chaud),
        "help": (svg(badge('<path d="M21.6 21.7a2 2 0 1 1 2.9 1.8c-.6.3-1 .7-1 1.3v.4" fill="none" stroke="#BADGE" '
                           'stroke-width="1.7" stroke-linecap="round"/><circle cx="23.5" cy="27.1" r="1" fill="#BADGE"/>')),
                 chaud),
        "copy": (svg(badge('<path d="M23.5 20.4v6.2M20.4 23.5h6.2" stroke="#BADGE" stroke-width="2" '
                           'stroke-linecap="round"/>')), chaud),
        "alias": (svg(badge('<path d="M21 26l5-5M22.2 21h3.8v3.8" fill="none" stroke="#BADGE" stroke-width="1.8" '
                            'stroke-linecap="round" stroke-linejoin="round"/>')), chaud),
        "context-menu": (svg(badge('<path d="M20.6 21.2h5.8M20.6 23.5h5.8M20.6 25.8h5.8" stroke="#BADGE" '
                                   'stroke-width="1.5" stroke-linecap="round"/>')), chaud),
        "move": (svg(croix()), (16, 16)),
        "ns-resize": (svg(double_fleche(0)), (16, 16)),
        "ew-resize": (svg(double_fleche(90)), (16, 16)),
        "nesw-resize": (svg(double_fleche(45)), (16, 16)),
        "nwse-resize": (svg(double_fleche(-45)), (16, 16)),
        "wait": ([svg(attente(s, i, 12)) for i in range(12)], (16, 16), 60 if not s.get("pixel") else 110),
        "progress": ([svg(fleche + f'<g transform="translate(13.5 13.5) scale(0.55)">{attente(s, i, 12)}</g>')
                      for i in range(12)], chaud, 60 if not s.get("pixel") else 110),
        "cell": (svg(f'<path d="M16 6v20M6 16h20" stroke="{trait}" stroke-width="{4.9 + ep}" stroke-linecap="round"/>'
                     f'<path d="M16 6v20M6 16h20" stroke="{fond if not s.get("opacite") else "#fff"}" stroke-width="3" '
                     f'stroke-linecap="round"/>'), (16, 16)),
        "zoom-in": (svg(loupe + f'<path d="M13.5 9.8v7.4M9.8 13.5h7.4" stroke="{acc}" stroke-width="2.2" '
                                f'stroke-linecap="round"/>'), (13.5, 13.5)),
        "zoom-out": (svg(loupe + f'<path d="M9.8 13.5h7.4" stroke="{acc}" stroke-width="2.2" '
                                 f'stroke-linecap="round"/>'), (13.5, 13.5)),
    }


# Noms supplémentaires attendus par les applications (X11, CSS, Qt, GTK, empreintes Qt)
ALIAS = {
    "default": ["left_ptr", "arrow", "top_left_arrow", "left_arrow", "right_ptr"],
    "pointer": ["hand1", "hand2", "pointing_hand", "9d800788f1b08800ae810202380a0822",
                "e29285e634086352946a0e7090d73106"],
    "grab": ["openhand", "fleur-open", "5aca4d189052212118709018842178c0"],
    "grabbing": ["closedhand", "dnd-none", "208530c400c041818281048008011002"],
    "text": ["xterm", "ibeam", "vertical-text"],
    "crosshair": ["cross", "tcross", "cross_reverse", "diamond_cross"],
    "not-allowed": ["forbidden", "crossed_circle", "no-drop", "dnd-no-drop", "circle",
                    "03b6e0fcb3499374a867c041f52298f0"],
    "help": ["question_arrow", "whats_this", "left_ptr_help", "5c6cd98b3f3ebcb1f9c7f1c204630408",
             "d9ce0ab605698f320427677b458ad60b"],
    "copy": ["dnd-copy", "1081e37283d90000800003c07f3ef6bf", "6407b0e94181790501fd1e167b474872"],
    "alias": ["link", "dnd-link", "3085a0e285430894940527032f8b26df", "640fb0e74195791501fd1ed57b41487f"],
    "context-menu": [],
    "move": ["fleur", "size_all", "all-scroll", "dnd-move", "4498f0e0c1937ffe01fd06f973665830",
             "9081237383d90e509aa00f00170e968f"],
    "ns-resize": ["n-resize", "s-resize", "size_ver", "sb_v_double_arrow", "v_double_arrow", "row-resize",
                  "split_v", "top_side", "bottom_side", "00008160000006810000408080010102",
                  "2870a09082c103050810ffdffffe0204"],
    "ew-resize": ["e-resize", "w-resize", "size_hor", "sb_h_double_arrow", "h_double_arrow", "col-resize",
                  "split_h", "left_side", "right_side", "028006030e0e7ebffc7f7070c0600140",
                  "14fef782d02440884392942c11205230"],
    "nesw-resize": ["ne-resize", "sw-resize", "size_bdiag", "fd_double_arrow", "top_right_corner",
                    "bottom_left_corner", "fcf1c3c7cd4491d801f1e1c78f100000", "50585d75b494802d0151028115016902"],
    "nwse-resize": ["nw-resize", "se-resize", "size_fdiag", "bd_double_arrow", "top_left_corner",
                    "bottom_right_corner", "c7088f0f3e6c8088236ef8e1e3e70000", "38c5dff7c7b8962045400281044508d2"],
    "wait": ["watch"],
    "progress": ["left_ptr_watch", "half-busy", "3ecb610c1bf2410f44200f48c40d3599",
                 "08e8e1c95fe2fc01f976f1e063a24ccd"],
    "cell": ["plus"],
    "zoom-in": [],
    "zoom-out": [],
}


def rendu(svg_txt, taille, pixel=False):
    """PNG RGBA. Pixel : dessiné à demi-taille puis agrandi ×2 sans lissage (bords nets, comme les vieux PC)."""
    base = taille if not pixel or taille < 32 else taille // 2
    with tempfile.NamedTemporaryFile("w", suffix=".svg", delete=False) as f:
        f.write(svg_txt)
    png = subprocess.run(["rsvg-convert", "-w", str(base), "-h", str(base), f.name],
                         capture_output=True, check=True).stdout
    os.unlink(f.name)
    im = Image.open(io.BytesIO(png)).convert("RGBA")
    if pixel:
        px = im.load()
        for y in range(im.height):
            for x in range(im.width):
                r, g, b, a = px[x, y]
                if a < 110:
                    px[x, y] = (0, 0, 0, 0)
                else:                                   # couleurs franches : noir, blanc ou la teinte
                    k = 255 / a
                    r, g, b = (min(255, int(c * k)) for c in (r, g, b))
                    lum = (r + g + b) / 3
                    sat = max(r, g, b) - min(r, g, b)
                    px[x, y] = ((r, g, b, 255) if sat > 60 else
                                ((255, 255, 255, 255) if lum > 127 else (0, 0, 0, 255)))
        if base != taille:
            im = im.resize((taille, taille), Image.NEAREST)
    return im


def xcursor(images):
    """images : [(nominal, Image RGBA, (hx, hy), délai)] → octets d'un fichier Xcursor."""
    entetes, corps = [], []
    position = 16 + 12 * len(images)
    for nominal, im, (hx, hy), delai in images:
        w, h = im.size
        px = bytearray()
        brut = im.convert("RGBA").tobytes()
        for i in range(0, len(brut), 4):                 # ARGB prémultiplié, petit-boutiste
            r, g, b, a = brut[i:i + 4]
            px += bytes((b * a // 255, g * a // 255, r * a // 255, a))
        bloc = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, nominal, 1, w, h, hx, hy, delai) + bytes(px)
        entetes.append(struct.pack("<III", 0xFFFD0002, nominal, position))
        corps.append(bloc)
        position += len(bloc)
    return b"Xcur" + struct.pack("<III", 16, 0x10000, len(images)) + b"".join(entetes) + b"".join(corps)


def generer(ident):
    s = PACKS[ident]
    sortie = os.path.join(ICONS, ident)
    dossier = os.path.join(sortie, "cursors")
    os.makedirs(dossier, exist_ok=True)
    for f in os.listdir(dossier):
        os.unlink(os.path.join(dossier, f))
    tout = formes(s)
    pixel = s.get("pixel", False)
    for nom, spec in tout.items():
        source, (hx, hy) = spec[0], spec[1]
        delai = spec[2] if len(spec) > 2 else 0
        cadres = source if isinstance(source, list) else [source]
        images = []
        for t in TAILLES:
            k = t / 32
            for c in cadres:
                images.append((t, rendu(c, t, pixel), (round(hx * k), round(hy * k)), delai))
        with open(os.path.join(dossier, nom), "wb") as f:
            f.write(xcursor(images))
        for a in ALIAS.get(nom, []):
            os.symlink(nom, os.path.join(dossier, a))
    with open(os.path.join(sortie, "index.theme"), "w") as f:
        f.write(f"[Icon Theme]\nName={s['nom']}\nComment={s['desc']}\n"
                "Inherits=breeze_cursors\n")
    if ident == "NounoursOS":
        with open(os.path.join(sortie, "cursor.theme"), "w") as f:
            f.write("[Icon Theme]\nInherits=NounoursOS\n")
    # Aperçu (Paramètres, documentation)
    noms = ["default", "pointer", "text", "wait", "progress", "move", "ew-resize", "not-allowed", "help", "copy"]
    ap = Image.new("RGBA", (len(noms) * 56, 56), (0, 0, 0, 0))
    for i, n in enumerate(noms):
        src = tout[n][0]
        ap.alpha_composite(rendu(src[3] if isinstance(src, list) else src, 48, pixel), (i * 56 + 4, 4))
    ap.save(os.path.join(sortie, "apercu.png"))
    print(f"{ident} : {len(tout)} formes, {sum(len(v) for v in ALIAS.values())} alias")


if __name__ == "__main__":
    for ident in sys.argv[1:] or PACKS:
        generer(ident)
