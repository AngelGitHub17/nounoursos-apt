#!/usr/bin/env python3
"""Style Plasma « NounoursOS » : barres, menus, bulles, notifications et widgets.

Cadres arrondis (9 morceaux KSvg), fond semi-transparent flouté par KWin, liseré fin et
ombre douce. Les couleurs suivent le schéma de couleurs actif (classes ColorScheme-*),
donc les 7 thèmes NounoursOS le colorent automatiquement.
Sortie : desktop/includes.chroot/usr/share/plasma/desktoptheme/nounoursos/
"""
import json
import os

ICI = os.path.dirname(os.path.abspath(__file__))
SORTIE = os.path.join(ICI, "..", "desktop", "includes.chroot", "usr", "share", "plasma", "desktoptheme", "nounoursos")

STYLE = """<style id="current-color-scheme" type="text/css">
.ColorScheme-Background { color:#fbf5ee; }
.ColorScheme-Text { color:#2a1f33; }
.ColorScheme-Highlight { color:#d98a3f; }
</style>"""


def reflets(r, L, place, T):
    """Verre façon « Liquid Glass » : liseré lumineux en haut qui s'éteint vers le bas, bande de lumière
    intérieure sous le bord haut, filet sombre très fin à l'extérieur pour détacher le verre du fond."""
    e = ['<linearGradient id="bande" x1="0" y1="0" x2="0" y2="1">'
         '<stop offset="0" stop-color="#fff" stop-opacity="0.34"/>'
         '<stop offset="0.55" stop-color="#fff" stop-opacity="0.08"/>'
         '<stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
         '<linearGradient id="cote" x1="0" y1="0" x2="0" y2="1">'
         '<stop offset="0" stop-color="#fff" stop-opacity="0.30"/>'
         '<stop offset="1" stop-color="#fff" stop-opacity="0.16"/></linearGradient>']
    ext = 'fill="#000" fill-opacity="0.16"'
    # coins du haut : arc lumineux + bande intérieure ; coins du bas : arc discret
    # Anneaux pleins (pas de trait : un trait déborde du morceau et Plasma l'agrandit d'un pixel,
    # ce qui dessine des petits carrés aux coins sur un verre aussi transparent)
    anneaux = {"topleft": (0, 0, f"M0,{r} A{r},{r} 0 0 1 {r},0 L{r},1 A{r - 1},{r - 1} 0 0 0 1,{r} Z", True),
               "topright": (2, 0, f"M0,0 A{r},{r} 0 0 1 {r},{r} L{r - 1},{r} A{r - 1},{r - 1} 0 0 0 0,1 Z", True),
               "bottomleft": (0, 2, f"M0,0 L1,0 A{r - 1},{r - 1} 0 0 0 {r},{r - 1} L{r},{r} A{r},{r} 0 0 1 0,0 Z", False),
               "bottomright": (2, 2, f"M{r},0 L{r - 1},0 A{r - 1},{r - 1} 0 0 1 0,{r - 1} L0,{r} A{r},{r} 0 0 0 {r},0 Z", False)}
    for nom, (i, j, d, haut) in anneaux.items():
        x, y = place(i, j)
        coul = 'fill="#fff" fill-opacity="0.62"' if haut else 'fill="#fff" fill-opacity="0.14"'
        bande = (f'<path d="M0,{r} A{r},{r} 0 0 1 {r},0 L{r},{r} Z" fill="url(#bande)"/>' if nom == "topleft" else
                 f'<path d="M0,0 A{r},{r} 0 0 1 {r},{r} L0,{r} Z" fill="url(#bande)"/>' if nom == "topright" else "")
        e.append(f'<g id="{nom}-reflet" transform="translate({x},{y})">{bande}<path d="{d}" {coul}/></g>')
    x, y = place(1, 0)
    e.append(f'<g id="top-reflet" transform="translate({x},{y})"><rect width="{L}" height="{r}" fill="url(#bande)"/>'
             f'<rect y="0" width="{L}" height="1" fill="#fff" fill-opacity="0.62"/></g>')
    x, y = place(1, 2)
    e.append(f'<g id="bottom-reflet" transform="translate({x},{y})"><rect y="{r - 1}" width="{L}" height="1" fill="#fff" fill-opacity="0.14"/></g>')
    for nom, i, lx in (("left", 0, 0), ("right", 2, r - 1)):
        x, y = place(i, 1)
        e.append(f'<g id="{nom}-reflet" transform="translate({x},{y})"><rect x="{lx}" width="1" height="{L}" fill="url(#cote)"/></g>')
    return e, ext


def cadre(r, marges, opacite, bord=0.13, ombre=20, decal=4, ombre_force=0.22, haut_ombre=None, verre=False,
          lisere_clair=None):
    """SVG d'un cadre à 9 morceaux (+ masque et ombre) de rayon r. verre=True : reflets façon Liquid Glass.
    lisere_clair : opacité d'un liseré blanc (dock du Mac) à la place du liseré de la couleur du texte."""
    e = []
    T = 64          # espacement entre les morceaux dans le document
    x0, y0 = 40, 40

    def place(i, j):
        return x0 + i * T, y0 + j * T

    fond = f'class="ColorScheme-Background" fill="currentColor" fill-opacity="{opacite}"'
    trait = (f'fill="#fff" fill-opacity="{lisere_clair}"' if lisere_clair is not None else
             f'class="ColorScheme-Text" fill="currentColor" fill-opacity="{bord}"')
    # coins
    coins = {"topleft": (0, 0, f"M0,{r} A{r},{r} 0 0 1 {r},0 L{r},{r} Z", f"M0,{r} A{r},{r} 0 0 1 {r},0 L{r},1 A{r - 1},{r - 1} 0 0 0 1,{r} Z"),
             "topright": (2, 0, f"M0,0 A{r},{r} 0 0 1 {r},{r} L0,{r} Z", f"M0,0 A{r},{r} 0 0 1 {r},{r} L{r - 1},{r} A{r - 1},{r - 1} 0 0 0 0,1 Z"),
             "bottomleft": (0, 2, f"M0,0 L{r},0 L{r},{r} A{r},{r} 0 0 1 0,0 Z", f"M0,0 L1,0 A{r - 1},{r - 1} 0 0 0 {r},{r - 1} L{r},{r} A{r},{r} 0 0 1 0,0 Z"),
             "bottomright": (2, 2, f"M0,0 L{r},0 A{r},{r} 0 0 1 0,{r} Z", f"M{r},0 L{r - 1},0 A{r - 1},{r - 1} 0 0 1 0,{r - 1} L0,{r} A{r},{r} 0 0 0 {r},0 Z")}
    for nom, (i, j, d, liseré) in coins.items():
        x, y = place(i, j)
        e.append(f'<g id="{nom}" transform="translate({x},{y})"><path d="{d}" {fond}/><path d="{liseré}" {trait}/>'
                 f'<rect width="{r}" height="{r}" fill="none"/></g>')
        e.append(f'<g id="mask-{nom}" transform="translate({x},{y + 3 * T})"><path d="{d}" fill="#000"/>'
                 f'<rect width="{r}" height="{r}" fill="none"/></g>')
    # bords et centre (étirés par Plasma)
    L = 10
    bords = {"top": (1, 0, L, r, (0, 0, L, 1)), "bottom": (1, 2, L, r, (0, r - 1, L, 1)),
             "left": (0, 1, r, L, (0, 0, 1, L)), "right": (2, 1, r, L, (r - 1, 0, 1, L))}
    for nom, (i, j, w, h, (lx, ly, lw, lh)) in bords.items():
        x, y = place(i, j)
        e.append(f'<g id="{nom}" transform="translate({x},{y})"><rect width="{w}" height="{h}" {fond}/>'
                 f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" {trait}/></g>')
        e.append(f'<rect id="mask-{nom}" x="{x}" y="{y + 3 * T}" width="{w}" height="{h}" fill="#000"/>')
    if verre:
        calques, _ = reflets(r, L, place, T)
        defs, morceaux = calques[0], calques[1:]
        e.insert(0, "<defs>" + defs + "</defs>")
        # Chaque reflet rejoint le morceau du même nom (Plasma ne dessine que les éléments à son id)
        for m in morceaux:
            nom = m.split('id="')[1].split('-reflet')[0]
            contenu = m.split('">', 1)[1].rsplit("</g>", 1)[0]
            for k, el in enumerate(e):
                if el.startswith(f'<g id="{nom}" '):
                    e[k] = el[:-4] + contenu + "</g>"
                elif el.startswith(f'<rect id="{nom}" ') and nom in ("top", "bottom", "left", "right"):
                    pass
            for k, el in enumerate(e):
                if el.startswith(f'<g id="{nom}" ') and contenu not in el:
                    e[k] = el[:-4] + contenu + "</g>"
    x, y = place(1, 1)
    e.append(f'<rect id="center" x="{x}" y="{y}" width="{L}" height="{L}" {fond}/>')
    e.append(f'<rect id="mask-center" x="{x}" y="{y + 3 * T}" width="{L}" height="{L}" fill="#000"/>')
    # marges intérieures (contenu)
    for k, (w, h) in {"top": (L, marges[0]), "bottom": (L, marges[2]), "left": (marges[3], L),
                      "right": (marges[1], L)}.items():
        e.append(f'<rect id="hint-{k}-margin" x="{x0 + 7 * T}" y="{y0 + list("tblr").index(k[0]) * T}" '
                 f'width="{w}" height="{h}" fill="none"/>')
    # Ombre douce, comme le style Breeze : les morceaux d'ombre chevauchent le cadre de « r » pixels
    # (shadow-hint-*-inset) et le dégradé démarre pile sur le bord arrondi. Sous le cadre, l'ombre est
    # transparente (sinon elle se verrait à travers le verre) ; hors du cadre elle s'efface sur « ombre » pixels.
    # Avant la 2.2, des morceaux carrés collés à un coin arrondi laissaient une encoche claire et des
    # rectangles gris autour des bulles.
    if ombre:
        ext, ins = ombre, r
        C = ext + ins
        f = ombre_force
        debut = ins / C

        def arrets():
            return (f'<stop offset="0" stop-color="#000" stop-opacity="0"/>'
                    f'<stop offset="{debut:.4f}" stop-color="#000" stop-opacity="0"/>'
                    f'<stop offset="{debut:.4f}" stop-color="#000" stop-opacity="{f:.3f}"/>'
                    f'<stop offset="{debut + (1 - debut) * 0.3:.4f}" stop-color="#000" stop-opacity="{f * 0.45:.3f}"/>'
                    f'<stop offset="{debut + (1 - debut) * 0.65:.4f}" stop-color="#000" stop-opacity="{f * 0.12:.3f}"/>'
                    '<stop offset="1" stop-color="#000" stop-opacity="0"/>')
        sx0, sy0 = x0 + 9 * T, y0
        # coins : le centre du dégradé est le centre de l'arrondi, c'est-à-dire le coin intérieur du morceau
        interieur = {"topleft": (1, 1), "topright": (0, 1), "bottomleft": (1, 0), "bottomright": (0, 0)}
        for k, (n, (ix, iy)) in enumerate(interieur.items()):
            px, py = sx0 + (k % 2) * T, sy0 + (k // 2) * T
            cx, cy = px + ix * C, py + iy * C
            e.append(f'<radialGradient id="g{n}" gradientUnits="userSpaceOnUse" cx="{cx}" cy="{cy}" r="{C}">'
                     f'{arrets()}</radialGradient>')
            e.append(f'<rect id="shadow-{n}" x="{px}" y="{py}" width="{C}" height="{C}" fill="url(#g{n})"/>')
        # bords : dégradé de l'intérieur (côté cadre) vers l'extérieur
        cotes = {"top": (L, C, 0, 1, 0, 0), "bottom": (L, C, 0, 0, 0, 1),
                 "left": (C, L, 1, 0, 0, 0), "right": (C, L, 0, 0, 1, 0)}
        for k, (n, (w, h, x1, y1, x2, y2)) in enumerate(cotes.items()):
            px, py = sx0 + k * T, sy0 + 2 * T
            e.append(f'<linearGradient id="l{n}" x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}">{arrets()}</linearGradient>')
            e.append(f'<rect id="shadow-{n}" x="{px}" y="{py}" width="{w}" height="{h}" fill="url(#l{n})"/>')
        e.append(f'<rect id="shadow-center" x="{sx0}" y="{sy0 + 3 * T}" width="{L}" height="{L}" fill="none"/>')
        for k, n in enumerate(("top", "bottom", "left", "right")):
            for j, (quoi, v) in enumerate((("margin", ext), ("inset", ins))):
                w, h = (2, v) if n in ("top", "bottom") else (v, 2)
                e.append(f'<rect id="shadow-hint-{n}-{quoi}" x="{sx0 + 4 * T + j * 20 + k * 4}" '
                         f'y="{sy0 + 3 * T}" width="{w}" height="{h}" fill="none"/>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{x0 + 16 * T}" height="{y0 + 9 * T}">'
            f'{STYLE}{"".join(e)}</svg>\n')


ELEMENTS = {
    # chemin : (rayon, marges haut/droite/bas/gauche, opacité translucide, ombre)
    "dialogs/background.svg": (14, (10, 10, 10, 10), 0.86, 18),
    "widgets/panel-background.svg": (16, (5, 8, 5, 8), 0.78, 10),
    "widgets/tooltip.svg": (10, (8, 10, 8, 10), 0.90, 10),
    "widgets/background.svg": (18, (14, 14, 14, 14), 0.80, 14),
}


# Verre façon Liquid Glass : bien plus clair (le flou et la saturation de KWin font le reste),
# coins plus ronds, reflets ; utilisé par le thème « Verre »
ELEMENTS_VERRE = {
    "dialogs/background.svg": (20, (12, 12, 12, 12), 0.42, 20),
    "widgets/panel-background.svg": (22, (6, 10, 6, 10), 0.30, 12),
    "widgets/tooltip.svg": (14, (8, 12, 8, 12), 0.55, 10),
    "widgets/background.svg": (24, (16, 16, 16, 16), 0.36, 16),
}


# Mac : dock en verre très arrondi au liseré clair et sans ombre (la barre de menus non plus), menus et bulles
# aux coins du Mac. La barre de menus (préfixe « north- ») est transparente sur le bureau, comme depuis macOS
# Sonoma, et se teinte quand une fenêtre la touche (dossier solid/, opacité adaptative de Plasma).
ELEMENTS_MAC = {
    "dialogs/background.svg": (12, (8, 8, 8, 8), 0.80, 22),
    "widgets/panel-background.svg": (22, (6, 10, 6, 10), 0.40, 0),
    "widgets/tooltip.svg": (8, (6, 10, 6, 10), 0.88, 10),
    "widgets/background.svg": (18, (14, 14, 14, 14), 0.62, 16),
}
NORD_MAC = {"": 0.0, "translucent/": 0.0, "solid/": 0.80, "opaque/": 1.0}


# Galet : grands rayons, matière pleine et blanche comme One UI (cartes plutôt que verre), ombre large et diffuse ;
# la barre et les widgets du bureau sont des pilules et des cartes très arrondies
ELEMENTS_GALET = {
    "dialogs/background.svg": (24, (12, 12, 12, 12), 0.96, 24),
    "widgets/panel-background.svg": (24, (6, 12, 6, 12), 0.92, 14),
    "widgets/tooltip.svg": (14, (8, 12, 8, 12), 0.94, 10),
    "widgets/background.svg": (28, (18, 18, 18, 18), 0.74, 18),
}


def prefixer(svg, prefixe):
    """Contenu d'un cadre (sans <svg> ni style) dont tous les identifiants prennent un préfixe (« north-topleft »,
    masques en « mask-north-topleft »), pour l'ajouter au fichier d'un autre cadre."""
    corps = svg.split("</style>", 1)[1].rsplit("</svg>", 1)[0]
    corps = corps.replace('id="mask-', f'id="mask-{prefixe}-').replace('url(#', f'url(#{prefixe}-')
    import re
    return re.sub(r'id="(?!mask-)', f'id="{prefixe}-', corps)


def ecrire_style(sortie, ident, nom, desc, elements, verre, plasmarc, normal=None, nord=None, lisere_clair=None):
    """Cadres du style dans « » (sans composition), translucent/ (avec flou), opaque/ et solid/ (barre quand une
    fenêtre la touche, opacité adaptative : sans ce dossier, Plasma prenait celui de Breeze).
    nord : opacités de la barre du haut (préfixe north- de panel-background) par dossier, sans liseré ni ombre."""
    for chemin, (r, marges, translucide, ombre) in elements.items():
        for sous, op in (("", normal or (0.62 if verre else 0.96)), ("translucent/", translucide), ("opaque/", 1.0),
                         ("solid/", 1.0)):
            p = os.path.join(sortie, sous + chemin)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            plein = sous in ("opaque/", "solid/")
            lc = lisere_clair if chemin == "widgets/panel-background.svg" and not plein else None
            contenu = cadre(r, marges, op, ombre=0 if plein else ombre, verre=verre and not plein, lisere_clair=lc)
            if nord is not None and chemin == "widgets/panel-background.svg":
                contenu = contenu.replace("</svg>", prefixer(cadre(r, marges, nord[sous], bord=0, ombre=0), "north")
                                          + "</svg>")
            with open(p, "w", encoding="utf-8") as f:
                f.write(contenu)
    meta = {"KPlugin": {"Authors": [{"Name": "NounoursCorp"}], "Id": ident, "Name": nom, "Description": desc,
                        "License": "CC-BY-SA-4.0", "Version": "2.2", "Website": "https://nounourscorp.fr/"},
            "X-Plasma-API-Minimum-Version": "6.0"}
    with open(os.path.join(sortie, "metadata.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=4, ensure_ascii=False)
    with open(os.path.join(sortie, "plasmarc"), "w") as f:
        # Pas de fichier « colors » : le style suit le schéma de couleurs du thème NounoursOS
        f.write(plasmarc)
    print(f"Style Plasma : {sortie}")


def generer():
    ecrire_style(SORTIE, "nounoursos", "NounoursOS",
                 "Style Plasma de NounoursOS : verre dépoli, coins arrondis, ombre douce", ELEMENTS, False,
                 "[ContrastEffect]\nenabled=true\ncontrast=0.25\nintensity=1.6\nsaturation=1.8\n\n"
                 "[BlurBehindEffect]\nenabled=true\ncontrast=0.9\nintensity=1.0\nsaturation=1.6\n\n"
                 "[AdaptiveTransparency]\nenabled=true\n")
    ecrire_style(SORTIE + "-verre", "nounoursos-verre", "NounoursOS Verre",
                 "Verre clair et lumineux façon Liquid Glass : très transparent, flou marqué, reflets sur les bords",
                 ELEMENTS_VERRE, True,
                 "[ContrastEffect]\nenabled=true\ncontrast=0.18\nintensity=1.15\nsaturation=2.2\n\n"
                 "[BlurBehindEffect]\nenabled=true\ncontrast=1.0\nintensity=1.1\nsaturation=2.2\n\n"
                 "[AdaptiveTransparency]\nenabled=false\n")
    ecrire_style(SORTIE + "-mac", "nounoursos-mac", "NounoursOS Mac",
                 "Barre de menus et dock en verre dépoli, menus aux coins arrondis, comme sur un Mac",
                 ELEMENTS_MAC, False,
                 "[ContrastEffect]\nenabled=true\ncontrast=0.2\nintensity=1.3\nsaturation=2.0\n\n"
                 "[BlurBehindEffect]\nenabled=true\ncontrast=1.0\nintensity=1.05\nsaturation=2.0\n\n"
                 "[AdaptiveTransparency]\nenabled=true\n", normal=0.78, nord=NORD_MAC, lisere_clair=0.30)
    widgets_mac(SORTIE + "-mac")
    ecrire_style(SORTIE + "-galet", "nounoursos-galet", "NounoursOS Galet",
                 "Barre, menus et widgets en cartes très arrondies, presque opaques, à l'ombre diffuse",
                 ELEMENTS_GALET, False,
                 "[ContrastEffect]\nenabled=true\ncontrast=0.2\nintensity=1.2\nsaturation=1.6\n\n"
                 "[BlurBehindEffect]\nenabled=true\ncontrast=1.0\nintensity=1.0\nsaturation=1.6\n\n"
                 "[AdaptiveTransparency]\nenabled=true\n", normal=0.97)
    widgets_galet(SORTIE + "-galet")


# --------------------------------------------------------------------------------------------------------------
# Galet (esprit One UI) : les autres pièces du style Plasma, pour que les panneaux de la zone de notification
# (Wi-Fi, son, Bluetooth…), les menus et la barre des tâches aient eux aussi l'allure du thème. Sans ces fichiers,
# Plasma prend ceux de Breeze (lignes fines, coins presque carrés, en-têtes séparés par un filet).
# --------------------------------------------------------------------------------------------------------------
STYLE_GALET = """<style id="current-color-scheme" type="text/css">
.ColorScheme-Background { color:#f6f6f8; }
.ColorScheme-Text { color:#111114; }
.ColorScheme-Highlight { color:#2d7ff9; }
.ColorScheme-ButtonBackground { color:#ffffff; }
.ColorScheme-NeutralText { color:#f59e0b; }
.ColorScheme-PositiveText { color:#2eb67d; }
</style>"""


def _attr(classe, opacite):
    return f'class="ColorScheme-{classe}" fill="currentColor" fill-opacity="{opacite}"'


def neuf(prefixe, r, x0, y0, fond=None, anneau=None, epaisseur=1.5, ligne=None, marges=None):
    """Les 9 morceaux d'un cadre arrondi nommés « <prefixe>-topleft »… (KSvg FrameSvg).
    fond / anneau : (classe de couleur, opacité) ou None ; ligne = (côté, épaisseur, retrait, classe, opacité) :
    trait posé sur un seul bord (indicateur de la barre des tâches : le bord est étiré entre les deux coins,
    donc le trait est centré et plus court que la tâche) ; marges = (haut, droite, bas, gauche)."""
    n = (lambda x: f"{prefixe}-{x}") if prefixe else (lambda x: x)
    L, S = 10, r + 14
    w = epaisseur
    e = []

    def place(i, j):
        return x0 + i * S, y0 + j * S

    ri = max(0.0, r - w)
    coins = {
        "topleft": (0, 0, f"M0,{r} A{r},{r} 0 0 1 {r},0 L{r},{r} Z",
                    f"M0,{r} A{r},{r} 0 0 1 {r},0 L{r},{w} A{ri},{ri} 0 0 0 {w},{r} Z"),
        "topright": (2, 0, f"M0,0 A{r},{r} 0 0 1 {r},{r} L0,{r} Z",
                     f"M0,0 A{r},{r} 0 0 1 {r},{r} L{r - w},{r} A{ri},{ri} 0 0 0 0,{w} Z"),
        "bottomleft": (0, 2, f"M0,0 L{r},0 L{r},{r} A{r},{r} 0 0 1 0,0 Z",
                       f"M0,0 L{w},0 A{ri},{ri} 0 0 0 {r},{r - w} L{r},{r} A{r},{r} 0 0 1 0,0 Z"),
        "bottomright": (2, 2, f"M0,0 L{r},0 A{r},{r} 0 0 1 0,{r} Z",
                        f"M{r},0 L{r - w},0 A{ri},{ri} 0 0 1 0,{r - w} L0,{r} A{r},{r} 0 0 0 {r},0 Z")}
    for nom, (i, j, d, bord) in coins.items():
        x, y = place(i, j)
        c = [f'<rect width="{r}" height="{r}" fill="none"/>']
        if fond:
            c.append(f'<path d="{d}" {_attr(*fond)}/>')
        if anneau:
            c.append(f'<path d="{bord}" {_attr(*anneau)}/>')
        e.append(f'<g id="{n(nom)}" transform="translate({x},{y})">{"".join(c)}</g>')
    bords = {"top": (1, 0, L, r, (0, 0, L, w)), "bottom": (1, 2, L, r, (0, r - w, L, w)),
             "left": (0, 1, r, L, (0, 0, w, L)), "right": (2, 1, r, L, (r - w, 0, w, L))}
    for nom, (i, j, bw, bh, (lx, ly, lw, lh)) in bords.items():
        x, y = place(i, j)
        c = [f'<rect width="{bw}" height="{bh}" fill="none"/>']
        if fond:
            c.append(f'<rect width="{bw}" height="{bh}" {_attr(*fond)}/>')
        if anneau:
            c.append(f'<rect x="{lx}" y="{ly}" width="{lw}" height="{lh}" {_attr(*anneau)}/>')
        if ligne and ligne[0] == nom:
            _, ep, ret, cl, op = ligne
            lr = {"bottom": (0, bh - ret - ep, bw, ep), "top": (0, ret, bw, ep),
                  "left": (ret, 0, ep, bh), "right": (bw - ret - ep, 0, ep, bh)}[nom]
            c.append(f'<rect x="{lr[0]}" y="{lr[1]}" width="{lr[2]}" height="{lr[3]}" rx="{ep / 2}" {_attr(cl, op)}/>')
        e.append(f'<g id="{n(nom)}" transform="translate({x},{y})">{"".join(c)}</g>')
    x, y = place(1, 1)
    c = [f'<rect width="{L}" height="{L}" fill="none"/>']
    if fond:
        c.append(f'<rect width="{L}" height="{L}" {_attr(*fond)}/>')
    e.append(f'<g id="{n("center")}" transform="translate({x},{y})">{"".join(c)}</g>')
    if marges:
        x, y = place(3, 0)
        for k, cote in enumerate(("top", "right", "bottom", "left")):
            v = marges[k]
            mw, mh = (L, v) if cote in ("top", "bottom") else (v, L)
            e.append(f'<rect id="{n("hint-" + cote + "-margin")}" x="{x + k * 14}" y="{y}" width="{mw}" '
                     f'height="{mh}" fill="none"/>')
    return e, 3 * S + 10


def _svg_galet(blocs):
    """Assemble des blocs (listes d'éléments, hauteur) les uns sous les autres. hint-stretch-borders : les bords
    sont étirés, pas répétés (sinon le trait arrondi de la barre des tâches devient un pointillé)."""
    e, y = ['<rect id="hint-stretch-borders" x="390" y="0" width="4" height="4" fill="none"/>'], 20
    for fabrique in blocs:
        morceaux, h = fabrique(y)
        e += morceaux
        y += h + 20
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="400" height="{y}">{STYLE_GALET}'
            f'{"".join(e)}</svg>\n')


def widgets_galet(sortie):
    def ecrire(chemin, contenu):
        p = os.path.join(sortie, chemin)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            f.write(contenu)

    # Éléments de liste (réseaux Wi-Fi, appareils Bluetooth, menus) : pastilles pleines teintées de l'accent,
    # sans liseré, comme les lignes de One UI
    r = 14
    vi = [lambda y: neuf("normal", r, 20, y, fond=("Text", 0)),
          lambda y: neuf("hover", r, 20, y, fond=("Highlight", 0.12)),
          lambda y: neuf("selected", r, 20, y, fond=("Highlight", 0.20)),
          lambda y: neuf("selected+hover", r, 20, y, fond=("Highlight", 0.26))]
    contenu = _svg_galet(vi)
    contenu = contenu.replace("</svg>", '<rect id="hint-tile-center" x="380" y="0" width="4" height="4" '
                                         'fill="none"/></svg>')
    ecrire("widgets/viewitem.svg", contenu)

    # Barre des tâches : fenêtre au premier plan = pastille teintée + trait d'accent ; fenêtre ouverte = petit
    # trait gris ; survol = pastille grise. Le trait est sur le bord tourné vers le bord de l'écran.
    blocs = []
    for sens, cote in (("", "bottom"), ("north-", "top"), ("west-", "left"), ("east-", "right")):
        etats = {"normal": (None, ("Text", 0.45)), "focus": (("Highlight", 0.16), ("Highlight", 1)),
                 "hover": (("Text", 0.09), ("Text", 0.45)), "minimized": (None, ("Text", 0.25)),
                 "attention": (("NeutralText", 0.22), ("NeutralText", 1)),
                 "progress": (("PositiveText", 0.22), None)}
        for etat, (fond, trait) in etats.items():
            ligne = (cote, 3, 1, *trait) if trait else None
            blocs.append(lambda y, p=sens + etat, f=fond, l=ligne: neuf(p, 12, 20, y, fond=f, ligne=l))
    ecrire("widgets/tasks.svg", _svg_galet(blocs))

    # En-têtes et pieds des panneaux : à plat (pas de filet ni de fond séparé), le titre se suffit
    ph = [lambda y: neuf("header", 8, 20, y, fond=("Background", 0)),
          lambda y: neuf("footer", 8, 20, y, fond=("Background", 0)),
          lambda y: neuf("", 8, 20, y, marges=(6, 8, 6, 8))]
    ecrire("widgets/plasmoidheading.svg", _svg_galet(ph))

    # Champs de saisie : pilule pleine sans bord (recherche de One UI), anneau d'accent quand on écrit
    le = [lambda y: neuf("base", 14, 20, y, fond=("Text", 0.07), marges=(6, 12, 6, 12)),
          lambda y: neuf("hover", 14, 20, y, fond=("Text", 0.04), marges=(0, 0, 0, 0)),
          lambda y: neuf("focus", 14, 20, y, anneau=("Highlight", 1), epaisseur=2, marges=(0, 0, 0, 0))]
    contenu = _svg_galet(le)
    ecrire("widgets/lineedit.svg", contenu.replace(
        "</svg>", '<rect id="hint-focus-over-base" x="380" y="0" width="4" height="4" fill="none"/></svg>'))

    # Boutons : pilules pleines, grises au repos, teintées d'accent quand on appuie ; boutons plats (barres
    # d'outils) : pastille grise au survol
    bt = [lambda y: neuf("normal", 15, 20, y, fond=("Text", 0.08), marges=(6, 14, 6, 14)),
          lambda y: neuf("pressed", 15, 20, y, fond=("Highlight", 0.30), marges=(6, 14, 6, 14)),
          lambda y: neuf("hover", 15, 20, y, anneau=("Highlight", 0.55), marges=(0, 0, 0, 0)),
          lambda y: neuf("focus", 15, 20, y, anneau=("Highlight", 1), epaisseur=2, marges=(0, 0, 0, 0)),
          lambda y: neuf("toolbutton-hover", 12, 20, y, fond=("Text", 0.09), marges=(0, 0, 0, 0)),
          lambda y: neuf("toolbutton-pressed", 12, 20, y, fond=("Highlight", 0.26), marges=(4, 6, 4, 6)),
          lambda y: neuf("toolbutton-focus", 12, 20, y, anneau=("Highlight", 1), epaisseur=2, marges=(0, 0, 0, 0))]
    ecrire("widgets/button.svg", _svg_galet(bt))



# --------------------------------------------------------------------------------------------------------------
# Mac : barre des tâches du dock. Pas de fond sous les icônes (ni au premier plan ni ouvertes) : un petit point
# allongé sous chaque application ouverte, comme le dock du Mac ; survol = pastille très légère.
# Le point est coupé en deux moitiés posées au bord intérieur des coins du bas, et le bord du bas (étiré entre
# eux) porte la bande du milieu. KSvg ne réduit PAS des coins plus larges que la moitié de la tâche : ils se
# chevauchent et les deux moitiés partent vers l'extérieur. Une tâche du dock fait environ 3,6 unités de grille
# (58 px pour 16, 65 px pour 18) : des coins de 25 px laissent 8 à 15 px au milieu, d'où un point de 13 à 20 px.
# --------------------------------------------------------------------------------------------------------------
def _tache_mac(prefixe, R, x0, y0, fond=None, point=None, rr=10, d=4, bas=3):
    """Morceaux d'une tâche du dock. fond = (classe, opacité) de la pastille (coins arrondis rr) ou None ;
    point = (classe, opacité) ou None ; d = diamètre du point ; bas = écart entre le point et le bord."""
    n = (lambda x: f"{prefixe}-{x}") if prefixe else (lambda x: x)
    L, S = 10, R + 14
    e = []

    def place(i, j):
        return x0 + i * S, y0 + j * S

    q = rr
    pleins = {"topleft": f"M0,{q} A{q},{q} 0 0 1 {q},0 L{R},0 L{R},{R} L0,{R} Z",
              "topright": f"M0,0 L{R - q},0 A{q},{q} 0 0 1 {R},{q} L{R},{R} L0,{R} Z",
              "bottomleft": f"M0,0 L{R},0 L{R},{R} L{q},{R} A{q},{q} 0 0 1 0,{R - q} Z",
              "bottomright": f"M0,0 L{R},0 L{R},{R - q} A{q},{q} 0 0 1 {R - q},{R} L0,{R} Z"}
    yp = R - bas - d                                   # haut du point
    r2 = d / 2
    moities = {"bottomleft": f"M{R},{yp} A{r2},{r2} 0 0 0 {R},{yp + d} Z",
               "bottomright": f"M0,{yp} A{r2},{r2} 0 0 1 0,{yp + d} Z"}
    for nom, (i, j) in {"topleft": (0, 0), "topright": (2, 0), "bottomleft": (0, 2), "bottomright": (2, 2)}.items():
        x, y = place(i, j)
        c = [f'<rect width="{R}" height="{R}" fill="none"/>']
        if fond:
            c.append(f'<path d="{pleins[nom]}" {_attr(*fond)}/>')
        if point and nom in moities:
            c.append(f'<path d="{moities[nom]}" {_attr(*point)}/>')
        e.append(f'<g id="{n(nom)}" transform="translate({x},{y})">{"".join(c)}</g>')
    for nom, (i, j, bw, bh) in {"top": (1, 0, L, R), "bottom": (1, 2, L, R), "left": (0, 1, R, L),
                                "right": (2, 1, R, L)}.items():
        x, y = place(i, j)
        c = [f'<rect width="{bw}" height="{bh}" fill="none"/>']
        if fond:
            c.append(f'<rect width="{bw}" height="{bh}" {_attr(*fond)}/>')
        if point and nom == "bottom":
            c.append(f'<rect y="{yp}" width="{bw}" height="{d}" {_attr(*point)}/>')
        e.append(f'<g id="{n(nom)}" transform="translate({x},{y})">{"".join(c)}</g>')
    x, y = place(1, 1)
    c = [f'<rect width="{L}" height="{L}" fill="none"/>'] + ([f'<rect width="{L}" height="{L}" {_attr(*fond)}/>']
                                                             if fond else [])
    e.append(f'<g id="{n("center")}" transform="translate({x},{y})">{"".join(c)}</g>')
    # Marges : l'icône garde presque toute la place (les coins sont grands mais vides)
    x, y = place(3, 0)
    for k, (cote, v) in enumerate((("top", 2), ("right", 2), ("bottom", bas + d + 1), ("left", 2))):
        mw, mh = (L, v) if cote in ("top", "bottom") else (v, L)
        e.append(f'<rect id="{n("hint-" + cote + "-margin")}" x="{x + k * 14}" y="{y}" width="{mw}" height="{mh}" '
                 'fill="none"/>')
    return e, 3 * S + 10


def widgets_mac(sortie):
    R = 25
    blocs = []
    etats = {"normal": (None, ("Text", 0.75)), "focus": (None, ("Text", 0.9)),
             "hover": (("Text", 0.07), ("Text", 0.75)), "launcher-hover": (("Text", 0.07), None),
             "minimized": (None, ("Text", 0.45)),
             "attention": (("NeutralText", 0.18), ("NeutralText", 1)), "progress": (("PositiveText", 0.16), None)}
    for etat, (fond, point) in etats.items():
        blocs.append(lambda y, p=etat, f=fond, pt=point: _tache_mac(p, R, 20, y, fond=f, point=pt))
    contenu = _svg_galet(blocs).replace(STYLE_GALET, STYLE_MAC)
    p = os.path.join(sortie, "widgets", "tasks.svg")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(contenu)


STYLE_MAC = """<style id="current-color-scheme" type="text/css">
.ColorScheme-Background { color:#ececec; }
.ColorScheme-Text { color:#1d1d1f; }
.ColorScheme-Highlight { color:#007aff; }
.ColorScheme-NeutralText { color:#ff9f0a; }
.ColorScheme-PositiveText { color:#34c759; }
</style>"""


if __name__ == "__main__":
    generer()
