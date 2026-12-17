#!/usr/bin/env python3
"""Style des applis NounoursOS (Kvantum), un par schéma de couleurs NounoursOS.

Base : KvGnome / KvGnomeDark (Kvantum, GPL-3.0+, dans assets/kvantum-base). Chaque couleur de la
base est transposée dans la palette du schéma (fond, vue, texte, accent) en gardant ses écarts de
luminosité : boutons arrondis, onglets plats et barres fines, aux couleurs de chaque thème.
Sortie : desktop/includes.chroot/usr/share/Kvantum/<Schéma>/<Schéma>.{kvconfig,svg}
"""
import colorsys
import configparser
import glob
import os
import re

ICI = os.path.dirname(os.path.abspath(__file__))
SHARE = os.path.join(ICI, "..", "desktop", "includes.chroot", "usr", "share")
BASE = os.path.join(ICI, "kvantum-base")
SORTIE = os.path.join(SHARE, "Kvantum")
EXCLUS = ("Retro",)            # le thème Rétro garde le style Oxygen


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hexa(c):
    return "#" + "".join(f"{max(0, min(255, round(v * 255))):02x}" for v in c)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def lum(c):
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def palette(fichier):
    cp = configparser.RawConfigParser()
    cp.optionxform = str
    cp.read(fichier, encoding="utf-8")
    g = lambda sec, k: tuple(int(x) / 255 for x in cp.get(sec, k).split(",")[:3])
    return {"fenetre": g("Colors:Window", "BackgroundNormal"), "vue": g("Colors:View", "BackgroundNormal"),
            "bouton": g("Colors:Button", "BackgroundNormal"), "texte": g("Colors:Window", "ForegroundNormal"),
            "doux": g("Colors:Window", "ForegroundInactive"), "accent": g("Colors:Selection", "BackgroundNormal"),
            "selection_texte": g("Colors:Selection", "ForegroundNormal"), "lien": g("Colors:View", "ForegroundLink")}


def transposeur(p, sombre):
    """Fonction couleur de la base → couleur NounoursOS."""
    if sombre:
        ancres = [(0.0, mix(p["vue"], (0, 0, 0), 0.45)), (lum(rgb("#2d2d2d")), p["vue"]),
                  (lum(rgb("#353535")), p["fenetre"]), (0.55, mix(p["fenetre"], p["texte"], 0.45)), (1.0, p["texte"])]
        accent0 = rgb("#15539e")
    else:
        ancres = [(0.0, p["texte"]), (0.45, mix(p["texte"], p["fenetre"], 0.5)),
                  (lum(rgb("#f6f5f4")), p["fenetre"]), (1.0, p["vue"] if lum(p["vue"]) >= lum(p["fenetre"])
                                                         else mix(p["fenetre"], (1, 1, 1), 0.6))]
        accent0 = rgb("#3584e4")
    h_acc, l_acc, s_acc = colorsys.rgb_to_hls(*p["accent"])
    l0 = colorsys.rgb_to_hls(*accent0)[1]

    def f(c):
        h, l, s = colorsys.rgb_to_hls(*c)
        if s > 0.3 and (0.5 < h < 0.7 or 0.72 < h < 0.82):          # bleus (accent) et violet (focus)
            return colorsys.hls_to_rgb(h_acc, max(0, min(1, l_acc + (l - l0))), s_acc)
        y = lum(c)
        for (y1, c1), (y2, c2) in zip(ancres, ancres[1:]):
            if y <= y2:
                return mix(c1, c2, 0 if y2 == y1 else max(0, min(1, (y - y1) / (y2 - y1))))
        return ancres[-1][1]
    return f


def generer():
    schemas = sorted(glob.glob(os.path.join(SHARE, "color-schemes", "NounoursOS*.colors")))
    n = 0
    for fichier in schemas:
        nom = os.path.basename(fichier)[:-7]
        if any(x in nom for x in EXCLUS):
            continue
        p = palette(fichier)
        sombre = nom.endswith("Sombre")
        base = "KvGnomeDark" if sombre else "KvGnome"
        f = transposeur(p, sombre)
        remplace = lambda m: hexa(f(rgb(m.group(0))))
        with open(os.path.join(BASE, base, base + ".svg"), encoding="utf-8") as fh:
            svg = re.sub(r"#[0-9a-fA-F]{6}\b", remplace, fh.read())
        with open(os.path.join(BASE, base, base + ".kvconfig"), encoding="utf-8") as fh:
            kv = fh.read()
        kv = re.sub(r"#[0-9a-fA-F]{6}\b", remplace, kv)
        # Couleurs principales : exactement celles du schéma
        exactes = {"window.color": p["fenetre"], "base.color": p["vue"], "alt.base.color": mix(p["vue"], p["fenetre"], 0.5),
                   "button.color": p["bouton"], "highlight.color": p["accent"], "text.color": p["texte"],
                   "window.text.color": p["texte"], "button.text.color": p["texte"], "highlight.text.color": p["selection_texte"],
                   "link.color": p["lien"], "inactive.highlight.color": mix(p["accent"], p["fenetre"], 0.45)}
        for k, v in exactes.items():
            kv = re.sub(rf"^{re.escape(k)}=.*$", f"{k}={hexa(v)}", kv, flags=re.M)
        kv = re.sub(r"=(black|white)\b", lambda m: "=" + hexa(p["texte"] if (m.group(1) == "black") != sombre
                                                               else p["vue"]), kv)
        reglages = {}
        if "Verre" in nom:
            # Thème Verre : menus, bulles et listes déroulantes translucides et floutés (les fenêtres
            # restent opaques, comme le verre d'Apple : la matière est réservée aux barres et menus)
            reglages = {"popup_blurring": "true", "reduce_menu_opacity": "28", "menu_blur_radius": "14",
                        "tooltip_blur_radius": "10", "menu_shadow_depth": "10"}
        elif "Mac" in nom:
            # Thème Mac : menus en verre dépoli, boutons de dialogue dans l'ordre du Mac (Annuler puis OK,
            # à droite), barres de défilement fines qui n'apparaissent qu'au survol, barre d'outils fondue
            # dans la barre de titre
            reglages = {"popup_blurring": "true", "reduce_menu_opacity": "18", "menu_blur_radius": "16",
                        "tooltip_blur_radius": "10", "menu_shadow_depth": "12", "dialog_button_layout": "1",
                        "transient_scrollbar": "true", "transient_groove": "true", "scroll_width": "10",
                        "merge_menubar_with_toolbar": "true", "toolbutton_style": "0"}
        elif "Galet" in nom:
            # Thème Galet : menus flottants floutés et bien arrondis par leur ombre, barres de défilement fines
            # qui n'apparaissent qu'au survol, boutons de dialogue « Annuler » puis « OK » à droite
            reglages = {"popup_blurring": "true", "reduce_menu_opacity": "10", "menu_blur_radius": "14",
                        "tooltip_blur_radius": "10", "menu_shadow_depth": "14", "transient_scrollbar": "true",
                        "transient_groove": "true", "scroll_width": "8", "dialog_button_layout": "1"}
        if reglages:
            for k, v in reglages.items():
                kv = re.sub(rf"^{k}=.*$", f"{k}={v}", kv, flags=re.M) if re.search(rf"^{k}=", kv, re.M) \
                    else kv.replace("[%General]\n", f"[%General]\n{k}={v}\n", 1)
        d = os.path.join(SORTIE, nom)
        os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, nom + ".svg"), "w", encoding="utf-8") as fh:
            fh.write(svg)
        with open(os.path.join(d, nom + ".kvconfig"), "w", encoding="utf-8") as fh:
            fh.write(f"# NounoursOS : généré par iso/assets/kvantum.py depuis {base} (Kvantum, GPL-3.0+)\n" + kv)
        n += 1
    print(f"{n} styles Kvantum : {SORTIE}")


if __name__ == "__main__":
    generer()
