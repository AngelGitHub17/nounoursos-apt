// NounoursOS — Fenêtre incrustée (image dans l'image) pour KWin 6.
// Meta+Alt+P : la fenêtre active rétrécit dans le coin inférieur droit, reste au-dessus des autres
// et sur tous les bureaux. Meta+Alt+P à nouveau : elle reprend sa place et sa taille.
var incrustees = {};            // identifiant interne → état d'avant

function zone(w) {
    return workspace.clientArea(KWin.PlacementArea, w);
}

function incruster(w) {
    var z = zone(w);
    var largeur = Math.max(320, Math.round(z.width * 0.28));
    var rapport = w.frameGeometry.height / Math.max(1, w.frameGeometry.width);
    var hauteur = Math.round(Math.min(Math.max(rapport, 0.45), 1.0) * largeur);
    incrustees[w.internalId] = {
        geo: { x: w.frameGeometry.x, y: w.frameGeometry.y, width: w.frameGeometry.width, height: w.frameGeometry.height },
        dessus: w.keepAbove, partout: w.onAllDesktops, max: (w.maximizeMode !== undefined ? w.maximizeMode : 0)
    };
    if (w.setMaximize) w.setMaximize(false, false);
    w.keepAbove = true;
    w.onAllDesktops = true;
    var marge = 24;
    w.frameGeometry = { x: z.x + z.width - largeur - marge, y: z.y + z.height - hauteur - marge,
                        width: largeur, height: hauteur };
}

function liberer(w) {
    var avant = incrustees[w.internalId];
    delete incrustees[w.internalId];
    w.keepAbove = avant.dessus;
    w.onAllDesktops = avant.partout;
    w.frameGeometry = avant.geo;
    if (avant.max === 3 && w.setMaximize) w.setMaximize(true, true);
}

function basculer() {
    var w = workspace.activeWindow;
    if (!w || !w.normalWindow || !w.moveable || !w.resizeable) return;
    if (incrustees[w.internalId]) liberer(w); else incruster(w);
}

workspace.windowRemoved.connect(function (w) { delete incrustees[w.internalId]; });
registerShortcut("NounoursOS : fenêtre incrustée", "Fenêtre incrustée (image dans l'image)", "Meta+Alt+P", basculer);
