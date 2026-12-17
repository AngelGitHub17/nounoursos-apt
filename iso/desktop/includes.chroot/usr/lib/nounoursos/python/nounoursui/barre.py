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
# Dock du Mac : le gestionnaire de fichiers d'abord, puis le lanceur (comme Launchpad), le reste ensuite
LANCEUR_TACHE = "applications:nounoursos-lanceur.desktop"
TACHES_MAC = ["applications:org.kde.dolphin.desktop", LANCEUR_TACHE, "preferred://browser",
              "applications:NounoursLauncher.desktop", "applications:nounoursos-jeux.desktop",
              "applications:org.kde.konsole.desktop", "applications:org.kde.kate.desktop",
              "applications:nounoursos-magasin.desktop", "applications:nounoursos-parametres.desktop"]
# Widgets du bureau propres à la disposition Mac (posés par elle, retirés en la quittant)
WIDGETS_MAC = ["org.nounoursos.calendrier", "org.nounoursos.cadran"]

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
function horloge(p, date, dessous, format) {
    var c = p.addWidget("org.kde.plasma.digitalclock");
    if (date) {
        c.currentConfigGroup = ["Appearance"];
        c.writeConfig("showDate", true);
        c.writeConfig("dateDisplayFormat", dessous ? "BelowTime" : "BesideTime");
        if (format) {
            // Barre de menus du Mac : « mer. 17 déc. 09:41 » à la taille du texte, pas agrandi à la hauteur de la barre
            c.writeConfig("dateFormat", "custom");
            c.writeConfig("customDateFormat", format);
            c.writeConfig("autoFontAndSize", false);
            c.writeConfig("fontSize", 10);
            c.writeConfig("fontWeight", 500);
        }
    }
}
// Widgets du bureau de la disposition Mac : retirés en la quittant, seulement ceux qu'elle a posés
function retirerWidgetsMac() {
    desktops().forEach(function (d) {
        d.widgets().forEach(function (w) {
            if (%WIDGETS_MAC%.indexOf(w.type) < 0) return;
            w.currentConfigGroup = ["General"];
            if (w.readConfig("poseParMac", false) == true || w.readConfig("poseParMac", "") == "true") w.remove();
        });
    });
}
// Sans les lanceurs propres au dock du Mac (le lanceur est un widget à part dans les autres dispositions)
function sansLanceurMac(liste) {
    return liste.filter(function (l) { return l != "%LANCEUR_TACHE%"; });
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
var liste = sansLanceurMac(vieille ? lanceurs(vieille, %TACHES%) : %TACHES%);
retirerWidgetsMac();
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
// Barre de menus, comme sur le Mac : menu de l'ourson, nom de l'application en gras, ses menus ; à droite la
// zone de notification (batterie, Wi-Fi…), la loupe de recherche, le Centre de contrôle et « mer. 17 déc. 09:41 ».
// Elle est transparente sur le bureau (style Plasma Mac) : opacité adaptative pour qu'elle se teinte quand une
// fenêtre la touche.
var hH = Math.round(gridUnit * 1.5);
var depuisClassique = !haut || !aWidget(haut, ["org.kde.plasma.appmenu"]);
if (haut) haut.remove();
var h = new Panel;
h.location = "top";
h.height = hH;
try { h.floating = false; } catch (e) {}
try { h.opacity = "adaptive"; } catch (e) {}
if ("%PLACE%" == "gauche") h.addWidget("%MENU%");
h.addWidget("org.nounoursos.appli");
h.addWidget("org.kde.plasma.appmenu");
h.addWidget("org.kde.plasma.panelspacer");
if ("%PLACE%" == "centre") { h.addWidget("%MENU%"); h.addWidget("org.kde.plasma.panelspacer"); }
h.addWidget("org.kde.plasma.systemtray");
h.addWidget("org.nounoursos.recherche");
h.addWidget("org.nounoursos.controle");
horloge(h, true, false, "ddd d MMM");
if ("%PLACE%" == "droite") h.addWidget("%MENU%");

// Dock : Fichiers, lanceur, applications épinglées ; un trait ; Téléchargements (en pile) et Corbeille
var liste = dock ? lanceurs(dock, %TACHES%) : %TACHES%;
if (liste.indexOf("%LANCEUR_TACHE%") < 0) {
    var i = liste.indexOf("applications:org.kde.dolphin.desktop");
    liste.splice(i >= 0 ? i + 1 : 0, 0, "%LANCEUR_TACHE%");
}
var dH = (dock && !depuisClassique) ? dock.height : Math.round(gridUnit * 3.4);
var cache = "dodgewindows";
if (dock) { try { cache = dock.hiding; } catch (e) {} dock.remove(); }
var d = new Panel;
d.location = "bottom";
d.height = dH;
try { d.alignment = "center"; } catch (e) {}
try { d.lengthMode = "fit"; } catch (e) {}
try { d.floating = true; } catch (e) {}
try { d.hiding = cache; } catch (e) {}
var t = ajouterTaches(d, liste, false);
t.writeConfig("iconSpacing", 1);
t.writeConfig("groupedTaskVisualization", 1);
t.writeConfig("interactiveMute", true);
t.writeConfig("indicateAudioStreams", true);
d.addWidget("org.nounoursos.separateur");
if ("%TELECHARGEMENTS%" != "") {
    var pile = d.addWidget("org.kde.plasma.folder");
    pile.currentConfigGroup = ["General"];
    pile.writeConfig("url", "%TELECHARGEMENTS%");
    pile.writeConfig("sortMode", 6);           // les plus récents d'abord, comme une pile du Mac
    pile.writeConfig("arrangement", 0);
}
d.addWidget("org.kde.plasma.trash");

// Bureau : calendrier du mois et horloge à aiguilles en haut à gauche, sous la barre de menus
desktops().forEach(function (b) {
    var deja = b.widgets().some(function (w) { return %WIDGETS_MAC%.indexOf(w.type) >= 0; });
    if (deja) return;
    var u = gridUnit, x = Math.round(u), y = Math.round(u * 2.6), c = Math.round(u * 9);
    %WIDGETS_MAC%.forEach(function (type, k) {
        var w = b.addWidget(type, x + k * (c + Math.round(u * 0.9)), y, c, c);
        w.currentConfigGroup = ["General"];
        w.writeConfig("poseParMac", true);
    });
});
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
var liste = sansLanceurMac(vieille ? lanceurs(vieille, %TACHES%) : %TACHES%);
if (vieille) vieille.remove();
retirerWidgetsMac();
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


def telechargements():
    """URL du dossier Téléchargements (xdg-user-dir), ou "" s'il n'existe pas."""
    try:
        d = subprocess.run(["xdg-user-dir", "DOWNLOAD"], capture_output=True, text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        d = ""
    if not d or d == os.path.expanduser("~") or not os.path.isdir(d):
        return ""
    return "file://" + d.replace("\\", "").replace('"', "")


def script(dispo, menu="ourson", place="gauche"):
    corps = {"mac": MAC, "galet": GALET}.get(dispo, CLASSIQUE)
    taches = json.dumps(TACHES_MAC if dispo == "mac" else TACHES_CLASSIQUE)
    return (COMMUN + corps).replace("%MENU%", MENUS[menu]).replace("%PLACE%", place) \
        .replace("%TACHES%", taches).replace("%LANCEUR_TACHE%", LANCEUR_TACHE).replace("%LANCEUR%", LANCEUR) \
        .replace("%WIDGETS_MAC%", json.dumps(WIDGETS_MAC)) \
        .replace("%TELECHARGEMENTS%", telechargements() if dispo == "mac" else "")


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
