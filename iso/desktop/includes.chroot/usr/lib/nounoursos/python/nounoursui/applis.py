"""Liste des applications du menu (sans Qt) : utilisée par le lanceur plein écran, le menu façon
Windows 7 (via nounoursos-applis-json) et la recherche. Compte aussi les lancements (« les plus utilisées »)."""
import configparser
import glob
import json
import os

CONFIG = os.path.join(os.environ.get("XDG_CONFIG_HOME", os.path.expanduser("~/.config")), "nounoursos",
                      "lanceur.json")
CATEGORIES = [
    ("Tout", None), ("Internet", {"Network", "WebBrowser", "Email", "Chat"}),
    ("Bureautique", {"Office", "WordProcessor", "Spreadsheet", "Presentation"}),
    ("Graphisme", {"Graphics", "Photography"}), ("Multimédia", {"AudioVideo", "Audio", "Video"}),
    ("Jeux", {"Game"}), ("Développement", {"Development"}), ("Accessoires", {"Utility"}),
    ("Système", {"System", "Settings"}),
]


def dossiers():
    base = [os.path.expanduser("~/.local/share/applications"), "/usr/local/share/applications",
            "/usr/share/applications", "/var/lib/flatpak/exports/share/applications",
            os.path.expanduser("~/.local/share/flatpak/exports/share/applications")]
    for d in os.environ.get("XDG_DATA_DIRS", "").split(":"):
        if d:
            base.append(os.path.join(d, "applications"))
    vus, out = set(), []
    for d in base:
        if d not in vus and os.path.isdir(d):
            vus.add(d)
            out.append(d)
    return out


def applis():
    """[{id, nom, icone, categories, chemin, mots}] sans les entrées cachées."""
    vus, out = set(), []
    for d in dossiers():
        for f in sorted(glob.glob(os.path.join(d, "**", "*.desktop"), recursive=True)):
            ident = os.path.relpath(f, d).replace("/", "-")
            if ident in vus:
                continue
            vus.add(ident)
            c = configparser.RawConfigParser(strict=False, interpolation=None)
            c.optionxform = str
            try:
                c.read(f, encoding="utf-8")
                e = c["Desktop Entry"]
            except (configparser.Error, KeyError, UnicodeDecodeError):
                continue
            if e.get("Type") != "Application" or e.get("NoDisplay") == "true" or e.get("Hidden") == "true":
                continue
            bureau = os.environ.get("XDG_CURRENT_DESKTOP", "KDE").split(":")
            if e.get("OnlyShowIn") and not set(e["OnlyShowIn"].strip(";").split(";")) & set(bureau):
                continue
            if e.get("NotShowIn") and set(e["NotShowIn"].strip(";").split(";")) & set(bureau):
                continue
            nom = e.get("Name[fr]") or e.get("Name") or ident
            out.append({"id": ident, "nom": nom, "icone": e.get("Icon", "application-x-executable"),
                        "categories": set(e.get("Categories", "").strip(";").split(";")), "chemin": f,
                        "mots": " ".join([nom, e.get("GenericName[fr]", e.get("GenericName", "")),
                                          e.get("Keywords[fr]", e.get("Keywords", "")), e.get("Comment[fr]", "")]).lower()})
    return out


def lire_usage():
    try:
        with open(CONFIG, encoding="utf-8") as f:
            return json.load(f).get("usage", {})
    except (OSError, ValueError):
        return {}


def compter(ident):
    u = lire_usage()
    u[ident] = u.get(ident, 0) + 1
    os.makedirs(os.path.dirname(CONFIG), exist_ok=True)
    with open(CONFIG, "w", encoding="utf-8") as f:
        json.dump({"usage": u}, f)


def sans_accents(s):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")
