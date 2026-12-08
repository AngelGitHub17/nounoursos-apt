#!/usr/bin/env python3
"""Logo NounoursOS pour fastfetch (et configuration en français).

Le logo est tiré de logo-256.png (généré par identite.py) : chaque caractère « ▀ » porte deux
pixels (haut : couleur du texte, bas : couleur du fond), en couleurs 24 bits. Les pixels
transparents restent vides. Sorties (paquet nounoursos-release, toutes les éditions) :
  common/includes.chroot/usr/share/nounoursos/fastfetch/logo.txt
  common/includes.chroot/etc/xdg/fastfetch/config.jsonc
"""
import json
import os

from PIL import Image

ICI = os.path.dirname(os.path.abspath(__file__))
COMMUN = os.path.join(ICI, "..", "common", "includes.chroot")
LARGEUR = 34                     # caractères ; hauteur = 2 pixels par ligne
def ansi(hexa):
    """fastfetch veut des codes ANSI, pas « #RRGGBB »."""
    h = hexa.lstrip("#")
    return "38;2;" + ";".join(str(int(h[i:i + 2], 16)) for i in (0, 2, 4))


MIEL, MIEL_CLAIR = ansi("#D98A3F"), ansi("#F5B862")


def rgb(p):
    return f"{p[0]};{p[1]};{p[2]}"


def logo():
    img = Image.open(os.path.join(COMMUN, "usr/share/nounoursos/logo-256.png")).convert("RGBA")
    boite = img.getbbox()                                    # sans les marges transparentes
    img = img.crop(boite)
    h = round(img.height * LARGEUR / img.width)
    h += h % 2
    img = img.resize((LARGEUR, h), Image.LANCZOS)
    px = img.load()
    lignes = []
    for y in range(0, h, 2):
        l = ""
        for x in range(LARGEUR):
            haut, bas = px[x, y], px[x, y + 1]
            v_h, v_b = haut[3] > 110, bas[3] > 110
            if v_h and v_b:
                l += f"\033[38;2;{rgb(haut)}m\033[48;2;{rgb(bas)}m▀\033[0m"
            elif v_h:
                l += f"\033[38;2;{rgb(haut)}m▀\033[0m"
            elif v_b:
                l += f"\033[38;2;{rgb(bas)}m▄\033[0m"
            else:
                l += " "
        lignes.append(l.rstrip())
    while lignes and not lignes[-1].strip():
        lignes.pop()
    return "\n".join(lignes) + "\n", LARGEUR, len(lignes)


def config(hauteur):
    cles = [  # module, libellé
        ("os", "Système"), ("host", "Ordinateur"), ("kernel", "Noyau"), ("uptime", "Allumé depuis"),
        ("packages", "Paquets"), ("de", "Bureau"), ("wm", "Fenêtres"), ("theme", "Thème"), ("icons", "Icônes"),
        ("font", "Police"), ("terminal", "Terminal"), ("shell", "Shell"), ("display", "Écran"),
        ("cpu", "Processeur"), ("gpu", "Carte graphique"), ("memory", "Mémoire"), ("swap", "Échange"),
        ("disk", "Disque"), ("localip", "Adresse locale"), ("battery", "Batterie"), ("locale", "Langue"),
    ]
    modules = ["title", {"type": "separator", "string": "─"}]
    for m, k in cles:
        modules.append({"type": m, "key": k})
    modules += ["break", {"type": "colors", "symbol": "circle"}]
    return {
        "$schema": "https://github.com/fastfetch-cli/fastfetch/raw/dev/doc/json_schema.json",
        "logo": {"type": "file-raw", "source": "/usr/share/nounoursos/fastfetch/logo.txt",
                 "width": LARGEUR, "height": hauteur, "padding": {"top": 1, "left": 2, "right": 3}},
        "display": {"separator": "  ", "color": {"keys": MIEL, "title": MIEL_CLAIR},
                    "key": {"width": 17}, "size": {"binaryPrefix": "jedec"},
                    "percent": {"type": 3}, "bar": {"char": {"elapsed": "■", "total": "·"}}},
        "modules": modules,
    }


def main():
    texte, _l, h = logo()
    d = os.path.join(COMMUN, "usr/share/nounoursos/fastfetch")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "logo.txt"), "w", encoding="utf-8") as f:
        f.write(texte)
    d = os.path.join(COMMUN, "etc/xdg/fastfetch")
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "config.jsonc"), "w", encoding="utf-8") as f:
        f.write("// NounoursOS : généré par iso/assets/fastfetch.py (logo de l'ourson, libellés en français).\n"
                "// Pour le vôtre : copiez ce fichier dans ~/.config/fastfetch/config.jsonc.\n")
        json.dump(config(h), f, ensure_ascii=False, indent=2)
        f.write("\n")
    print(f"logo {LARGEUR}×{h}")


if __name__ == "__main__":
    main()
