// NounoursOS — Temps d'écran : chaque changement de fenêtre active est signalé au service
// fr.nounourscorp.TempsEcran (lancé à la demande par D-Bus), qui compte le temps par application.
function signaler(w) {
    var classe = (w && w.normalWindow && !w.skipTaskbar) ? String(w.resourceClass || "") : "";
    callDBus("fr.nounourscorp.TempsEcran", "/tempsecran", "fr.nounourscorp.TempsEcran", "Active", classe);
}
workspace.windowActivated.connect(signaler);
signaler(workspace.activeWindow);
