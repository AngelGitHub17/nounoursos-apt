// Partie visible de la note (sans dépendance Plasma : testable seule).
import QtQuick
import QtQuick.Controls as QQC2

Rectangle {
    id: note
    property string texte: ""
    property string couleur: "miel"
    property int taille: 15
    signal modifie(string t)

    // Couleurs de papier : claires, peu saturées, texte prune
    readonly property var papiers: ({ "miel": "#FBE7B5", "menthe": "#D5EEDC", "ciel": "#D6E6F7",
                                       "lavande": "#E6DDF5", "rose": "#F8DCE2", "papier": "#F5F1EA" })
    color: papiers[couleur] || papiers.miel
    radius: 10
    border.width: 1
    border.color: Qt.darker(color, 1.12)

    Timer { id: attente; interval: 600; onTriggered: note.modifie(zone.text) }

    QQC2.ScrollView {
        anchors.fill: parent
        anchors.margins: 12
        QQC2.TextArea {
            id: zone
            text: note.texte
            placeholderText: "Écrivez ici…"
            placeholderTextColor: Qt.rgba(0.16, 0.11, 0.24, 0.45)
            color: "#2A1B3D"
            font.family: "Inter"
            font.pixelSize: note.taille
            wrapMode: TextEdit.Wrap
            selectByMouse: true
            background: null
            onTextChanged: if (text !== note.texte) attente.restart()
        }
    }
}
