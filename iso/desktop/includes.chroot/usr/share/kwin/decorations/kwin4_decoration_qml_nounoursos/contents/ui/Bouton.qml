// Bouton rond NounoursOS (fermer, réduire, agrandir…), symbole visible au survol de la barre
import QtQuick
import org.kde.kwin.decoration

DecorationButton {
    id: bouton
    property real taille: 14
    width: taille + 8
    height: taille + 8
    readonly property bool actif: decoration.client.active
    readonly property color teinte: {
        switch (buttonType) {
        case DecorationOptions.DecorationButtonClose: return "#E5584F";
        case DecorationOptions.DecorationButtonMinimize: return "#F2B54C";
        case DecorationOptions.DecorationButtonMaximizeRestore: return "#5CB85C";
        default: return root.textColor;
        }
    }
    readonly property bool rond: buttonType === DecorationOptions.DecorationButtonClose
        || buttonType === DecorationOptions.DecorationButtonMinimize
        || buttonType === DecorationOptions.DecorationButtonMaximizeRestore
    Rectangle {
        anchors.centerIn: parent
        width: bouton.taille; height: bouton.taille; radius: width / 2
        visible: bouton.rond
        color: !bouton.enabled ? Qt.rgba(0.5, 0.5, 0.5, 0.35)
             : (bouton.actif || root.survolBoutons) ? (bouton.pressed ? Qt.darker(bouton.teinte, 1.25) : bouton.teinte)
             : Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, 0.22)
        border.width: 1
        border.color: Qt.rgba(0, 0, 0, 0.12)
        Behavior on color { ColorAnimation { duration: 120 } }
        // Symboles (au survol)
        Canvas {
            anchors.fill: parent
            visible: root.survolBoutons && bouton.enabled
            onVisibleChanged: requestPaint()
            onPaint: {
                var c = getContext("2d"); c.reset();
                c.strokeStyle = "rgba(60,20,10,0.75)"; c.lineWidth = 1.4; c.lineCap = "round";
                var w = width, m = w * 0.3;
                c.beginPath();
                if (bouton.buttonType === DecorationOptions.DecorationButtonClose) {
                    c.moveTo(m, m); c.lineTo(w - m, w - m); c.moveTo(w - m, m); c.lineTo(m, w - m);
                } else if (bouton.buttonType === DecorationOptions.DecorationButtonMinimize) {
                    c.moveTo(m, w / 2); c.lineTo(w - m, w / 2);
                } else {
                    c.moveTo(w / 2, m); c.lineTo(w / 2, w - m); c.moveTo(m, w / 2); c.lineTo(w - m, w / 2);
                }
                c.stroke();
            }
        }
    }
    // Autres boutons (épingler, aide…) : simple pastille discrète
    Rectangle {
        anchors.centerIn: parent
        visible: !bouton.rond
        width: bouton.taille; height: bouton.taille; radius: 4
        color: bouton.hovered ? Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, 0.15) : "transparent"
        Rectangle {
            anchors.centerIn: parent; width: 5; height: 5; radius: 2.5
            color: bouton.toggled ? root.accent : Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, 0.6)
        }
    }
}
