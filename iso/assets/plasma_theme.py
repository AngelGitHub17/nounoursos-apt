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


def cadre(r, marges, opacite, bord=0.13, ombre=20, decal=4, ombre_force=0.22, haut_ombre=None, verre=False):
    """SVG d'un cadre à 9 morceaux (+ masque et ombre) de rayon r. verre=True : reflets façon Liquid Glass."""
    e = []
    T = 64          # espacement entre les morceaux dans le document
    x0, y0 = 40, 40

    def place(i, j):
        return x0 + i * T, y0 + j * T

    fond = f'class="ColorScheme-Background" fill="currentColor" fill-opacity="{opacite}"'
    trait = f'class="ColorScheme-Text" fill="currentColor" fill-opacity="{bord}"'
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


# Mac : barre de menus en verre (plate : non flottante, Plasma retire ses coins sur les bords de l'écran),
# dock en verre très arrondi, menus et bulles aux coins du Mac, liseré très fin
ELEMENTS_MAC = {
    "dialogs/background.svg": (12, (8, 8, 8, 8), 0.80, 22),
    "widgets/panel-background.svg": (20, (6, 10, 6, 10), 0.46, 14),
    "widgets/tooltip.svg": (8, (6, 10, 6, 10), 0.88, 10),
    "widgets/background.svg": (18, (14, 14, 14, 14), 0.62, 16),
}


# Galet : grands rayons, matière presque opaque (cartes pleines plutôt que verre), ombre large et diffuse ;
# la barre et les widgets du bureau sont des pilules et des cartes très arrondies
ELEMENTS_GALET = {
    "dialogs/background.svg": (24, (12, 12, 12, 12), 0.90, 24),
    "widgets/panel-background.svg": (24, (6, 12, 6, 12), 0.84, 14),
    "widgets/tooltip.svg": (14, (8, 12, 8, 12), 0.94, 10),
    "widgets/background.svg": (28, (18, 18, 18, 18), 0.74, 18),
}


def ecrire_style(sortie, ident, nom, desc, elements, verre, plasmarc, normal=None):
    for chemin, (r, marges, translucide, ombre) in elements.items():
        for sous, op in (("", normal or (0.62 if verre else 0.96)), ("translucent/", translucide), ("opaque/", 1.0)):
            p = os.path.join(sortie, sous + chemin)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "w", encoding="utf-8") as f:
                f.write(cadre(r, marges, op, ombre=0 if sous == "opaque/" else ombre,
                              verre=verre and sous != "opaque/"))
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
                 "[AdaptiveTransparency]\nenabled=true\n", normal=0.78)
    ecrire_style(SORTIE + "-galet", "nounoursos-galet", "NounoursOS Galet",
                 "Barre, menus et widgets en cartes très arrondies, presque opaques, à l'ombre diffuse",
                 ELEMENTS_GALET, False,
                 "[ContrastEffect]\nenabled=true\ncontrast=0.2\nintensity=1.2\nsaturation=1.6\n\n"
                 "[BlurBehindEffect]\nenabled=true\ncontrast=1.0\nintensity=1.0\nsaturation=1.6\n\n"
                 "[AdaptiveTransparency]\nenabled=true\n", normal=0.97)


if __name__ == "__main__":
    generer()
