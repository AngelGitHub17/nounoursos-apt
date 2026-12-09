// Feux tricolores façon Mac : pastilles de 12 px (fermer rouge, réduire jaune, agrandir vert), grises quand la
// fenêtre n'est pas active, symboles (×, −, flèches en diagonale) visibles au survol du groupe de boutons
import QtQuick
import org.kde.kwin.decoration

DecorationButton {
    id: bouton
    property real taille: 12
    width: taille + 2
    height: taille + 2
    readonly property bool actif: decoration.client.active
    readonly property bool fermer: buttonType === DecorationOptions.DecorationButtonClose
    readonly property bool reduire: buttonType === DecorationOptions.DecorationButtonMinimize
    readonly property bool agrandir: buttonType === DecorationOptions.DecorationButtonMaximizeRestore
    readonly property bool rond: fermer || reduire || agrandir
    readonly property color teinte: fermer ? "#FF5F57" : reduire ? "#FEBC2E" : agrandir ? "#28C840" : root.textColor
    readonly property color bord: fermer ? "#E0443E" : reduire ? "#DEA123" : agrandir ? "#1AAB29" : "transparent"
    readonly property color encre: fermer ? "#4D0000" : reduire ? "#995700" : "#006500"
    readonly property bool allume: actif || root.survolBoutons

    Rectangle {
        anchors.centerIn: parent
        width: bouton.taille; height: bouton.taille; radius: width / 2
        visible: bouton.rond
        color: !bouton.enabled ? (root.sombre ? Qt.rgba(1, 1, 1, 0.12) : Qt.rgba(0, 0, 0, 0.10))
             : bouton.allume ? (bouton.pressed ? Qt.darker(bouton.teinte, 1.18) : bouton.teinte)
             : (root.sombre ? Qt.rgba(1, 1, 1, 0.20) : Qt.rgba(0, 0, 0, 0.16))
        border.width: 0.5
        border.color: bouton.allume && bouton.enabled ? bouton.bord : Qt.rgba(0, 0, 0, 0.08)
        Behavior on color { ColorAnimation { duration: 100 } }
        Canvas {
            id: symbole
            anchors.fill: parent
            visible: root.survolBoutons && bouton.enabled
            onVisibleChanged: requestPaint()
            Connections {
                target: decoration.client
                function onMaximizedChanged() { symbole.requestPaint() }
            }
            onPaint: {
                var c = getContext("2d"); c.reset();
                var w = width, m = w * 0.29;
                c.strokeStyle = bouton.encre; c.fillStyle = bouton.encre;
                c.lineWidth = 1.2; c.lineCap = "round";
                if (bouton.fermer) {
                    c.beginPath();
                    c.moveTo(m + 0.4, m + 0.4); c.lineTo(w - m - 0.4, w - m - 0.4);
                    c.moveTo(w - m - 0.4, m + 0.4); c.lineTo(m + 0.4, w - m - 0.4);
                    c.stroke();
                } else if (bouton.reduire) {
                    c.beginPath(); c.moveTo(m - 0.5, w / 2); c.lineTo(w - m + 0.5, w / 2); c.stroke();
                } else if (bouton.agrandir) {
                    // Deux triangles opposés : vers l'extérieur pour agrandir, vers le centre pour restaurer
                    var k = w / 2, d = w * 0.27, e = decoration.client.maximized ? -1 : 1;
                    c.beginPath();
                    if (e > 0) {
                        c.moveTo(k - d, k - d); c.lineTo(k + d * 0.35, k - d); c.lineTo(k - d, k + d * 0.35);
                        c.closePath();
                        c.moveTo(k + d, k + d); c.lineTo(k - d * 0.35, k + d); c.lineTo(k + d, k - d * 0.35);
                    } else {
                        c.moveTo(k - 0.6, k - 0.6); c.lineTo(k - 0.6 - d * 1.05, k - 0.6); c.lineTo(k - 0.6, k - 0.6 - d * 1.05);
                        c.closePath();
                        c.moveTo(k + 0.6, k + 0.6); c.lineTo(k + 0.6 + d * 1.05, k + 0.6); c.lineTo(k + 0.6, k + 0.6 + d * 1.05);
                    }
                    c.closePath();
                    c.fill();
                }
            }
        }
    }
    // Autres boutons (épingler, aide…) : pastille discrète
    Rectangle {
        anchors.centerIn: parent
        visible: !bouton.rond
        width: bouton.taille; height: bouton.taille; radius: 3
        color: bouton.hovered ? Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, 0.15) : "transparent"
        Rectangle {
            anchors.centerIn: parent; width: 4; height: 4; radius: 2
            color: bouton.toggled ? "#007AFF" : Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, 0.55)
        }
    }
}
