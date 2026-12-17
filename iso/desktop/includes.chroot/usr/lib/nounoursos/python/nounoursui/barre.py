"""Barre des tâches et dock : reconstruction propre, choix du menu (ourson ou Windows 7) et de sa place.

Plasma range les widgets ajoutés après coup à la fin de la barre, quel que soit AppletOrder : pour
remettre de l'ordre (et changer de menu), on recrée la barre avec ses widgets dans le bon ordre, en
gardant les applications épinglées et la taille choisie. Le bureau (fond, widgets) n'est pas touché.
N'importe pas Qt.
"""
import json
import os
import subprocess

from . import read_conf, write_conf, CONFIG_DIR

MENUS = {"ourson": "org.nounoursos.menu", "windows7": "org.nounoursos.menu7"}
PLACES = ("gauche", "centre", "droite")
LANCEUR = "file:///usr/share/applications/nounoursos-lanceur.desktop"
TACHES_CLASSIQUE = ["applications:org.kde.dolphin.desktop", "preferred://browser",
                    "applications:NounoursLauncher.desktop", "applications:org.kde.konsole.desktop",
                    "applications:nounoursos-magasin.desktop", "applications:nounoursos-parametres.desktop"]
TACHES_MAC = ["applications:org.kde.dolphin.desktop", "preferred://browser", "applications:NounoursLauncher.desktop",
              "applications:nounoursos-jeux.desktop", "applications:org.kde.konsole.desktop",
              "applications:org.kde.kate.desktop", "applications:nounoursos-magasin.desktop",
              "applications:nounoursos-parametres.desktop"]

# Fonctions JavaScript communes (API de script de Plasma)
COMMUN = r"""
var MENUS = ["org.nounoursos.menu", "org.nounoursos.menu7", "org.kde.plasma.kickoff", "org.kde.plasma.kicker",
             "org.kde.plasma.kickerdash"];
function aWidget(p, types) {
    var w = p.widgets();
    for (var i = 0; i < w.length; i++) if (types.indexOf(w[i].type) >= 0) return w[i];
    return null;
}
function lanceurs(p, defaut) {
    var t = aWidget(p, ["org.kde.plasma.icontasks", "org.kde.plasma.taskmanager"]);
    if (!t) return defaut;
    t.currentConfigGroup = ["General"];
    var l = t.readConfig("launchers", "");
    if (typeof l === "string") l = l === "" ? [] : l.split(",");
    return l.length ? l : defaut;
}
function ajouterTaches(p, liste, centre) {
    var t = p.addWidget("org.kde.plasma.icontasks");
    t.currentConfigGroup = ["General"];
    t.writeConfig("launchers", liste);
    t.writeConfig("showToolTips", true);
    t.writeConfig("highlightWindows", true);
    t.writeConfig("minimizeActiveTaskOnClick", true);
    t.writeConfig("unhideOnAttention", true);
    if (centre) t.writeConfig("fill", false);
    return t;
}
function ajouterLanceur(p) {
    var l = p.addWidget("org.kde.plasma.icon");
    l.currentConfigGroup = ["General"];
    l.writeConfig("url", "%LANCEUR%");
}
function horloge(p, date, dessous) {
    var c = p.addWidget("org.kde.plasma.digitalclock");
    if (date) {
        c.currentConfigGroup = ["Appearance"];
        c.writeConfig("showDate", true);
        c.writeConfig("dateDisplayFormat", dessous ? "BelowTime" : "BesideTime");
    }
}
"""

CLASSIQUE = r"""
var vieille = null, barreMac = null;
panels().forEach(function (p) {
    if (p.location == "bottom" && aWidget(p, ["org.kde.plasma.icontasks", "org.kde.plasma.taskmanager"])) vieille = p;
    // Barre du haut de la disposition Mac (menu global) : la zone de notification passe en bas
    else if (p.location == "top" && aWidget(p, ["org.kde.plasma.appmenu"])) barreMac = p;
});
var depuisMac = !!barreMac;
if (barreMac) barreMac.remove();
var liste = vieille ? lanceurs(vieille, %TACHES%) : %TACHES%;
// Venant du dock de la disposition Mac : hauteur d'une barre des tâches, pas celle du dock
var hauteur = (vieille && !depuisMac) ? vieille.height : Math.round(gridUnit * 2.6);
var flottante = true;
if (vieille) { try { flottante = vieille.floating; } catch (e) {} vieille.remove(); }

var p = new Panel;
p.location = "bottom";
p.height = hauteur;
try { p.floating = flottante; } catch (e) {}
if ("%PLACE%" == "centre") p.addWidget("org.kde.plasma.panelspacer");
if ("%PLACE%" != "droite") p.addWidget("%MENU%");
ajouterLanceur(p);
ajouterTaches(p, liste, "%PLACE%" == "centre");
if ("%PLACE%" == "centre") p.addWidget("org.kde.plasma.panelspacer");
p.addWidget("org.kde.plasma.marginsseparator");
p.addWidget("org.nounoursos.controle");
p.addWidget("org.kde.plasma.systemtray");
horloge(p, false);
if ("%PLACE%" == "droite") p.addWidget("%MENU%");
print("ok");
"""

MAC = r"""
var haut = null, dock = null;
panels().forEach(function (p) {
    if (p.location == "top") haut = p;
    else if (p.location == "bottom" && aWidget(p, ["org.kde.plasma.icontasks", "org.kde.plasma.taskmanager"])) dock = p;
});
// Barre du haut : menu, menu global, Centre de contrôle, zone de notification, horloge
var hH = haut ? haut.height : Math.round(gridUnit * 1.6);
// Venant de la barre des tâches Classique (pas de barre du haut à menu global) : hauteur d'un dock
var depuisClassique = !haut || !aWidget(haut, ["org.kde.plasma.appmenu"]);
if (haut) haut.remove();
var h = new Panel;
h.location = "top";
h.height = hH;
try { h.floating = false; } catch (e) {}
if ("%PLACE%" == "gauche") h.addWidget("%MENU%");
h.addWidget("org.kde.plasma.appmenu");
h.addWidget("org.kde.plasma.panelspacer");
if ("%PLACE%" == "centre") { h.addWidget("%MENU%"); h.addWidget("org.kde.plasma.panelspacer"); }
h.addWidget("org.nounoursos.controle");
h.addWidget("org.kde.plasma.systemtray");
horloge(h, true);
if ("%PLACE%" == "droite") h.addWidget("%MENU%");

// Dock : lanceur, applications épinglées, corbeille
var liste = dock ? lanceurs(dock, %TACHES%) : %TACHES%;
var dH = (dock && !depuisClassique) ? dock.height : Math.round(gridUnit * 3.2);
var cache = "dodgewindows";
if (dock) { try { cache = dock.hiding; } catch (e) {} dock.remove(); }
var d = new Panel;
d.location = "bottom";
d.height = dH;
try { d.alignment = "center"; } catch (e) {}
try { d.lengthMode = "fit"; } catch (e) {}
try { d.floating = true; } catch (e) {}
try { d.hiding = cache; } catch (e) {}
ajouterLanceur(d);
var t = ajouterTaches(d, liste, false);
t.writeConfig("iconSpacing", 2);
t.writeConfig("groupedTaskVisualization", 1);
t.writeConfig("interactiveMute", true);
d.addWidget("org.kde.plasma.marginsseparator");
d.addWidget("org.kde.plasma.trash");
print("ok");
"""

# Galet (esprit Samsung DeX / One UI) : une seule barre en bas, en pilule flottante sur toute la largeur, un peu
# plus haute ; menu et applications à gauche, Centre de contrôle (le « volet rapide »), notifications et heure
# avec la date en dessous à droite. Les applications ouvertes sont marquées d'un petit trait (style Plasma Galet).
GALET = r"""
var vieille = null;
panels().forEach(function (p) {
    if (p.location == "bottom" && aWidget(p, ["org.kde.plasma.icontasks", "org.kde.plasma.taskmanager"])) vieille = p;
    else if (p.location == "top" && aWidget(p, ["org.kde.plasma.appmenu"])) p.remove();
});
var liste = vieille ? lanceurs(vieille, %TACHES%) : %TACHES%;
if (vieille) vieille.remove();
var p = new Panel;
p.location = "bottom";
p.height = Math.round(gridUnit * 3);
try { p.floating = true; } catch (e) {}
try { p.lengthMode = "fill"; } catch (e) {}
if ("%PLACE%" == "centre") p.addWidget("org.kde.plasma.panelspacer");
if ("%PLACE%" != "droite") p.addWidget("%MENU%");
ajouterLanceur(p);
var t = ajouterTaches(p, liste, "%PLACE%" == "centre");
t.writeConfig("iconSpacing", 2);
t.writeConfig("maxStripes", 1);
if ("%PLACE%" == "centre") p.addWidget("org.kde.plasma.panelspacer");
p.addWidget("org.kde.plasma.marginsseparator");
p.addWidget("org.nounoursos.controle");
p.addWidget("org.kde.plasma.systemtray");
horloge(p, true, true);
if ("%PLACE%" == "droite") p.addWidget("%MENU%");
print("ok");
"""

DISPOSITIONS = ("classique", "mac", "galet")


def reglages():
    c = read_conf("apparence.conf", {"menu": "ourson", "menu_place": "gauche"})
    menu = c.get("menu") if c.get("menu") in MENUS else "ourson"
    place = c.get("menu_place") if c.get("menu_place") in PLACES else "gauche"
    return menu, place


def disposition():
    try:
        with open(os.path.join(CONFIG_DIR, "disposition")) as f:
            d = f.read().strip()
    except OSError:
        d = ""
    return d if d in DISPOSITIONS else "classique"


def script(dispo, menu="ourson", place="gauche"):
    corps = {"mac": MAC, "galet": GALET}.get(dispo, CLASSIQUE)
    taches = json.dumps(TACHES_MAC if dispo == "mac" else TACHES_CLASSIQUE)
    return (COMMUN + corps).replace("%MENU%", MENUS[menu]).replace("%PLACE%", place) \
        .replace("%TACHES%", taches).replace("%LANCEUR%", LANCEUR)


def executer(js):
    try:
        r = subprocess.run(["gdbus", "call", "--session", "--dest", "org.kde.plasmashell", "--object-path",
                            "/PlasmaShell", "--method", "org.kde.PlasmaShell.evaluateScript", js],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0 and "ok" in r.stdout


def reconstruire(menu=None, place=None):
    """Recrée la barre (et le dock en disposition Mac, la barre façon DeX en disposition Galet) avec le menu et la place choisis."""
    m, p = reglages()
    menu, place = menu or m, place or p
    write_conf("apparence.conf", {"menu": menu, "menu_place": place})
    return executer(script(disposition(), menu, place))
