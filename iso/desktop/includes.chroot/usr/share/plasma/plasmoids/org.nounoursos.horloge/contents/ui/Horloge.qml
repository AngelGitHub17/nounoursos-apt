// Partie visible de l'horloge (sans dépendance Plasma : testable seule).
// Sobre : la date au-dessus, l'heure en grand, chiffres à chasse fixe (l'heure ne « danse » pas).
import QtQuick
import QtQuick.Effects

Item {
    id: horloge
    property color accent: "#F3B562"      // gardé pour compatibilité, plus utilisé
    property color texte: "#FFFFFF"
    property date maintenant: new Date()

    Timer {
        // calé sur la minute : inutile de redessiner chaque seconde
        interval: 1000; running: true; repeat: true; triggeredOnStart: true
        onTriggered: if (new Date().getMinutes() !== horloge.maintenant.getMinutes() || !horloge.maintenant) horloge.maintenant = new Date()
    }

    Column {
        id: contenu
        anchors.centerIn: parent
        spacing: -horloge.height * 0.03

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: {
                const t = Qt.locale("fr_FR").toString(horloge.maintenant, "dddd d MMMM")
                return t.charAt(0).toUpperCase() + t.slice(1)
            }
            color: horloge.texte
            opacity: 0.9
            font.pixelSize: Math.max(13, horloge.height * 0.14)
            font.family: "Inter"
            font.weight: Font.Medium
        }
        Text {
            readonly property real taille: Math.min(horloge.height * 0.66, horloge.width * 0.34)
            anchors.horizontalCenter: parent.horizontalCenter
            text: Qt.formatTime(horloge.maintenant, "HH:mm")
            color: horloge.texte
            font.pixelSize: taille
            font.family: "Inter"
            font.weight: Font.DemiBold
            font.features: { "tnum": 1 }
            font.letterSpacing: -taille * 0.02
        }
    }
    MultiEffect {
        source: contenu
        anchors.fill: contenu
        shadowEnabled: true
        shadowColor: "#55000000"
        shadowBlur: 0.45
        shadowVerticalOffset: 1
    }
}
