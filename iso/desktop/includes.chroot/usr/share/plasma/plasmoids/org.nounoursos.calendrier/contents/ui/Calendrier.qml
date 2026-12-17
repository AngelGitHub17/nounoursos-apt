// Partie visible du calendrier (sans dépendance Plasma : testable seule). Tuile du mois façon Mac : nom du mois
// en rouge, initiales des jours, week-end atténué, jour même dans une pastille rouge.
import QtQuick

Item {
    id: cal
    property bool sombre: false
    property color rouge: sombre ? "#FF453A" : "#FF3B30"
    property date maintenant: new Date()
    readonly property color carte: sombre ? "#1C1C1E" : "#FFFFFF"
    readonly property color texte: sombre ? "#F5F5F7" : "#1D1D1F"
    readonly property color doux: sombre ? "#8E8E93" : "#8A8A8E"
    readonly property int annee: maintenant.getFullYear()
    readonly property int mois: maintenant.getMonth()
    readonly property int decalage: (new Date(annee, mois, 1).getDay() + 6) % 7       // lundi = 0
    readonly property int jours: new Date(annee, mois + 1, 0).getDate()
    readonly property int lignes: Math.ceil((decalage + jours) / 7)
    readonly property real cote: Math.min(width, height)
    readonly property real pas: (cote - marge * 2) / 7
    readonly property real marge: cote * 0.085

    Timer {   // change de jour à minuit
        interval: 30000; running: true; repeat: true
        onTriggered: if (new Date().getDate() !== cal.maintenant.getDate()) cal.maintenant = new Date()
    }

    Rectangle {   // ombre douce sous la tuile
        anchors.fill: tuile
        anchors.topMargin: 3; anchors.bottomMargin: -3
        radius: tuile.radius
        color: "#000000"
        opacity: cal.sombre ? 0.35 : 0.10
    }
    Rectangle {
        id: tuile
        width: cal.cote; height: cal.cote
        anchors.centerIn: parent
        radius: cal.cote * 0.13
        color: cal.carte
        border.width: 1
        border.color: cal.sombre ? Qt.rgba(1, 1, 1, 0.08) : Qt.rgba(0, 0, 0, 0.05)

        Text {
            id: titre
            x: cal.marge + cal.pas * 0.12
            y: cal.marge * 0.9
            text: {
                const t = Qt.locale("fr_FR").standaloneMonthName(cal.mois, Locale.LongFormat)
                return t.charAt(0).toUpperCase() + t.slice(1)
            }
            color: cal.rouge
            font.pixelSize: cal.cote * 0.078
            font.weight: Font.Bold
        }
        Grid {
            id: grille
            x: cal.marge
            anchors.top: titre.bottom
            anchors.topMargin: cal.cote * 0.035
            columns: 7
            Repeater {
                model: ["L", "M", "M", "J", "V", "S", "D"]
                Text {
                    width: cal.pas; height: cal.pas * 0.82
                    horizontalAlignment: Text.AlignHCenter; verticalAlignment: Text.AlignVCenter
                    text: modelData
                    color: index >= 5 ? cal.doux : cal.texte
                    font.pixelSize: cal.cote * 0.058
                    font.weight: Font.Bold
                }
            }
            Repeater {
                model: cal.lignes * 7
                Item {
                    readonly property int jour: index - cal.decalage + 1
                    readonly property bool valide: jour >= 1 && jour <= cal.jours
                    readonly property bool aujourdhui: valide && jour === cal.maintenant.getDate()
                    width: cal.pas; height: Math.min(cal.pas, (tuile.height - grille.y - cal.marge * 0.7) / cal.lignes)
                    Rectangle {
                        anchors.centerIn: parent
                        width: Math.min(parent.width, parent.height) * 0.9; height: width; radius: width / 2
                        color: cal.rouge
                        visible: parent.aujourdhui
                    }
                    Text {
                        anchors.centerIn: parent
                        text: parent.valide ? parent.jour : ""
                        color: parent.aujourdhui ? "#FFFFFF" : (index % 7 >= 5 ? cal.doux : cal.texte)
                        font.pixelSize: cal.cote * 0.06
                        font.weight: parent.aujourdhui ? Font.Bold : Font.DemiBold
                        font.features: { "tnum": 1 }
                    }
                }
            }
        }
    }
}
