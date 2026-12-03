// Partie visible du moniteur (sans dépendance Plasma : testable seule).
// Trois jauges en anneau (processeur, mémoire, disque) et le débit réseau sur une ligne.
import QtQuick
import QtQuick.Layouts
import QtQuick.Shapes

Rectangle {
    id: m
    property color accent: "#D98A3F"
    property real cpu: 0
    property real ram: 0
    property string ramTexte: ""
    property real disque: 0
    property real temperature: 0
    property string descente: "—"
    property string montee: "—"
    readonly property color clair: "#F6F1EA"

    radius: 22
    color: Qt.rgba(0.07, 0.05, 0.10, 0.50)

    component Anneau: ColumnLayout {
        id: a
        property string nom
        property real valeur: 0          // 0..100
        property string detail: ""
        property bool alerte: valeur >= 90
        spacing: 6
        Layout.fillWidth: true
        Item {
            id: cercle
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Math.min(m.width / 3.6, m.height * 0.52)
            Layout.preferredHeight: Layout.preferredWidth
            Shape {
                anchors.fill: parent
                preferredRendererType: Shape.CurveRenderer
                ShapePath {   // piste
                    strokeColor: Qt.rgba(1, 1, 1, 0.13); strokeWidth: Math.max(4, cercle.width * 0.09)
                    fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: cercle.width / 2; centerY: cercle.height / 2
                                   radiusX: cercle.width * 0.44; radiusY: radiusX
                                   startAngle: 0; sweepAngle: 360 }
                }
                ShapePath {   // valeur
                    strokeColor: a.alerte ? "#FF7A6B" : m.clair; strokeWidth: Math.max(4, cercle.width * 0.09)
                    fillColor: "transparent"; capStyle: ShapePath.RoundCap
                    PathAngleArc { centerX: cercle.width / 2; centerY: cercle.height / 2
                                   radiusX: cercle.width * 0.44; radiusY: radiusX
                                   startAngle: -90; sweepAngle: Math.max(2, 3.6 * Math.min(100, a.valeur))
                                   Behavior on sweepAngle { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } } }
                }
            }
            Text {
                anchors.centerIn: parent
                text: Math.round(a.valeur) + "<font size='1'>%</font>"
                textFormat: Text.StyledText
                color: m.clair; font.family: "Inter"; font.weight: Font.DemiBold
                font.pixelSize: Math.round(parent.width * 0.26)
                font.features: { "tnum": 1 }
            }
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: a.nom; color: m.clair; opacity: 0.85
            font.family: "Inter"; font.pixelSize: 12; font.weight: Font.Medium
        }
        Text {
            Layout.alignment: Qt.AlignHCenter
            text: a.detail || " "; color: m.clair; opacity: 0.6
            font.family: "Inter"; font.pixelSize: 11
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 6
            Anneau { nom: "Processeur"; valeur: m.cpu
                     detail: m.temperature > 0 ? Math.round(m.temperature) + " °C" : ""
                     alerte: m.cpu >= 90 || m.temperature >= 88 }
            Anneau { nom: "Mémoire"; valeur: m.ram; detail: m.ramTexte }
            Anneau { nom: "Disque"; valeur: m.disque }
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 18
            Text { text: "Réception  " + m.descente; color: m.clair; opacity: 0.7; font.family: "Inter"; font.pixelSize: 12 }
            Text { text: "Envoi  " + m.montee; color: m.clair; opacity: 0.7; font.family: "Inter"; font.pixelSize: 12 }
        }
    }
}
