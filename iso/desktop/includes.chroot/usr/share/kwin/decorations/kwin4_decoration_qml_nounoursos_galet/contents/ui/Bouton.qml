// Bouton rond de la décoration Galet : symbole fin, disque qui apparaît au survol (rouge pour fermer)
import QtQuick
import org.kde.kwin.decoration

DecorationButton {
    id: bouton
    width: 28
    height: 28
    readonly property bool fermer: buttonType === DecorationOptions.DecorationButtonClose
    readonly property bool reduire: buttonType === DecorationOptions.DecorationButtonMinimize
    readonly property bool agrandir: buttonType === DecorationOptions.DecorationButtonMaximizeRestore
    readonly property color encre: fermer && (hovered || pressed) ? "#FFFFFF"
        : Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, decoration.client.active ? 0.85 : 0.40)

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: bouton.fermer ? (bouton.pressed ? "#C9302C" : "#E5484D")
             : Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, bouton.pressed ? 0.20 : 0.10)
        opacity: bouton.hovered || bouton.pressed || bouton.toggled ? 1 : 0
        Behavior on opacity { NumberAnimation { duration: 120 } }
    }
    Canvas {
        id: symbole
        anchors.centerIn: parent
        width: 12; height: 12
        onVisibleChanged: requestPaint()
        Connections {
            target: decoration.client
            function onMaximizedChanged() { symbole.requestPaint() }
            function onActiveChanged() { symbole.requestPaint() }
        }
        Connections { target: bouton; function onHoveredChanged() { symbole.requestPaint() } }
        onPaint: {
            var c = getContext("2d"); c.reset();
            var w = width;
            c.strokeStyle = bouton.encre; c.fillStyle = bouton.encre;
            c.lineWidth = 1.5; c.lineCap = "round"; c.lineJoin = "round";
            c.beginPath();
            if (bouton.fermer) {
                c.moveTo(1.5, 1.5); c.lineTo(w - 1.5, w - 1.5);
                c.moveTo(w - 1.5, 1.5); c.lineTo(1.5, w - 1.5);
            } else if (bouton.reduire) {
                c.moveTo(1, w / 2); c.lineTo(w - 1, w / 2);
            } else if (bouton.agrandir) {
                if (decoration.client.maximized) {
                    c.roundedRect(0.75, 3.25, w - 4, w - 4, 2.5, 2.5);
                    c.moveTo(3.5, 0.75); c.lineTo(w - 2.5, 0.75); c.quadraticCurveTo(w - 0.75, 0.75, w - 0.75, 2.5);
                    c.lineTo(w - 0.75, w - 3.5);
                } else {
                    c.roundedRect(0.75, 0.75, w - 1.5, w - 1.5, 3, 3);
                }
            } else {
                c.arc(w / 2, w / 2, 2, 0, 2 * Math.PI);
                c.fill();
            }
            c.stroke();
        }
    }
}
