// NounoursOS — disposition « Mac » pour Plasma 6 (même résultat que barre.py, disposition « mac »)
// Barre de menus transparente en haut (ourson, nom de l'application, menus ; zone de notification, recherche,
// Centre de contrôle, date et heure), dock en verre en bas, calendrier et horloge à aiguilles sur le bureau.

// --- Fond d'écran et widgets du bureau -------------------------------------------
var desks = desktopsForActivity(currentActivity());
for (var i = 0; i < desks.length; i++) {
    desks[i].wallpaperPlugin = "org.kde.image";
    desks[i].currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    desks[i].writeConfig("Image", "file:///usr/share/wallpapers/NounoursOS-Theme-Mac/");
    var u = gridUnit, c = Math.round(u * 9);
    ["org.nounoursos.calendrier", "org.nounoursos.cadran"].forEach(function (type, k) {
        var w = desks[i].addWidget(type, Math.round(u) + k * (c + Math.round(u * 0.9)), Math.round(u * 2.6), c, c);
        w.currentConfigGroup = ["General"];
        w.writeConfig("poseParMac", true);
    });
}

// --- Barre de menus --------------------------------------------------------------
var top = new Panel;
top.location = "top";
top.height = Math.round(gridUnit * 1.5);
try { top.floating = false; } catch (e) {}
top.addWidget("org.nounoursos.menu");          // l'ourson, à la place de la pomme
top.addWidget("org.nounoursos.appli");         // nom de l'application au premier plan, en gras
top.addWidget("org.kde.plasma.appmenu");
top.addWidget("org.kde.plasma.panelspacer");
top.addWidget("org.kde.plasma.systemtray");
top.addWidget("org.nounoursos.recherche");
top.addWidget("org.nounoursos.controle");
var clock = top.addWidget("org.kde.plasma.digitalclock");
clock.currentConfigGroup = ["Appearance"];
clock.writeConfig("showDate", true);
clock.writeConfig("dateDisplayFormat", "BesideTime");
clock.writeConfig("dateFormat", "custom");
clock.writeConfig("customDateFormat", "ddd d MMM");
clock.writeConfig("autoFontAndSize", false);
clock.writeConfig("fontSize", 10);
clock.writeConfig("fontWeight", 500);

// --- Dock --------------------------------------------------------------------------
var dock = new Panel;
dock.location = "bottom";
dock.height = Math.round(gridUnit * 3.4);
try { dock.alignment = "center"; } catch (e) {}
try { dock.lengthMode = "fit"; } catch (e) {}      // Plasma ≥ 6.1
try { dock.floating = true; } catch (e) {}
try { dock.hiding = "dodgewindows"; } catch (e) {}

var tasks = dock.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
    "applications:org.kde.dolphin.desktop",
    "applications:nounoursos-lanceur.desktop",      // lanceur plein écran (aussi Meta+A), comme Launchpad
    "preferred://browser",
    "applications:NounoursLauncher.desktop",
    "applications:nounoursos-jeux.desktop",
    "applications:org.kde.konsole.desktop",
    "applications:org.kde.kate.desktop",
    "applications:nounoursos-magasin.desktop",
    "applications:nounoursos-parametres.desktop"
]);
tasks.writeConfig("iconSpacing", 1);
// Dock : aperçus des fenêtres au survol, badges de notification (automatiques), son coupable
tasks.writeConfig("showToolTips", true);
tasks.writeConfig("highlightWindows", true);
tasks.writeConfig("groupedTaskVisualization", 1);
tasks.writeConfig("interactiveMute", true);
tasks.writeConfig("indicateAudioStreams", true);
tasks.writeConfig("minimizeActiveTaskOnClick", true);
tasks.writeConfig("unhideOnAttention", true);

dock.addWidget("org.nounoursos.separateur");
dock.addWidget("org.kde.plasma.trash");
