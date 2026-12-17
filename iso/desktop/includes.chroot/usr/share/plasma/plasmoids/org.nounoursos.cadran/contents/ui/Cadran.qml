// Partie visible de l'horloge à aiguilles (sans dépendance Plasma : testable seule) : tuile translucide, cadran
// rond aux chiffres en gras, aiguilles arrondies et trotteuse orange, comme l'horloge des widgets du Mac.
import QtQuick

Item {
    id: horloge
    property bool sombre: false
    property date maintenant: new Date()
    readonly property real cote: Math.min(width, height)
    readonly property real r: cote * 0.42                    // rayon du cadran
    readonly property color face: sombre ? "#1C1C1E" : "#FFFFFF"
    readonly property color encre: sombre ? "#F5F5F7" : "#1D1D1F"
    readonly property color trotteuse: "#FF9500"

    Timer {
        interval: 1000; running: horloge.visible; repeat: true; triggeredOnStart: true
        onTriggered: horloge.maintenant = new Date()
    }

    Rectangle {
        id: tuile
        width: horloge.cote; height: horloge.cote
        anchors.centerIn: parent
        radius: horloge.cote * 0.13
        color: horloge.sombre ? Qt.rgba(0, 0, 0, 0.30) : Qt.rgba(1, 1, 1, 0.32)
        border.width: 1
        border.color: horloge.sombre ? Qt.rgba(1, 1, 1, 0.10) : Qt.rgba(1, 1, 1, 0.45)

        Rectangle {
            id: cadran
            anchors.centerIn: parent
            width: horloge.r * 2; height: width; radius: width / 2
            color: horloge.face
            border.width: 1
            border.color: Qt.rgba(0, 0, 0, horloge.sombre ? 0.4 : 0.06)

            Repeater {   // graduations des minutes, plus marquées aux heures
                model: 60
                Rectangle {
                    readonly property bool heure: index % 5 === 0
                    width: heure ? Math.max(1.5, horloge.r * 0.018) : Math.max(1, horloge.r * 0.01)
                    height: horloge.r * (heure ? 0.07 : 0.045)
                    x: cadran.width / 2 - width / 2
                    y: horloge.r * 0.04
                    color: horloge.encre
                    opacity: heure ? 0.55 : 0.28
                    transform: Rotation { origin.x: width / 2; origin.y: horloge.r * 0.96; angle: index * 6 }
                }
            }
            Repeater {   // chiffres
                model: 12
                Text {
                    readonly property real a: (index + 1) * Math.PI / 6
                    text: index + 1
                    x: cadran.width / 2 + Math.sin(a) * horloge.r * 0.72 - width / 2
                    y: cadran.height / 2 - Math.cos(a) * horloge.r * 0.72 - height / 2
                    color: horloge.encre
                    font.pixelSize: horloge.r * 0.2
                    font.weight: Font.DemiBold
                }
            }
            Item {   // aiguilles : même centre que le cadran
                anchors.fill: parent
                Rectangle {
                    id: aiguilleH
                    readonly property real h: (horloge.maintenant.getHours() % 12) + horloge.maintenant.getMinutes() / 60
                    width: horloge.r * 0.075; height: horloge.r * 0.56; radius: width / 2
                    x: parent.width / 2 - width / 2; y: parent.height / 2 - height + width / 2
                    color: horloge.encre; antialiasing: true
                    transform: Rotation { origin.x: horloge.r * 0.0375; origin.y: horloge.r * 0.56 - horloge.r * 0.0375; angle: aiguilleH.h * 30 }
                }
                Rectangle {
                    id: aiguilleM
                    readonly property real m: horloge.maintenant.getMinutes() + horloge.maintenant.getSeconds() / 60
                    width: horloge.r * 0.06; height: horloge.r * 0.84; radius: width / 2
                    x: parent.width / 2 - width / 2; y: parent.height / 2 - height + width / 2
                    color: horloge.encre; antialiasing: true
                    transform: Rotation { origin.x: horloge.r * 0.03; origin.y: horloge.r * 0.84 - horloge.r * 0.03; angle: aiguilleM.m * 6 }
                }
                Rectangle {
                    width: Math.max(1.2, horloge.r * 0.018); height: horloge.r * 1.04
                    x: parent.width / 2 - width / 2; y: parent.height / 2 - horloge.r * 0.86
                    color: horloge.trotteuse; antialiasing: true
                    transform: Rotation { origin.x: Math.max(1.2, horloge.r * 0.018) / 2; origin.y: horloge.r * 0.86
                                          angle: horloge.maintenant.getSeconds() * 6 }
                }
                Rectangle {
                    anchors.centerIn: parent
                    width: horloge.r * 0.07; height: width; radius: width / 2
                    color: horloge.trotteuse
                    border.width: Math.max(1, width * 0.25); border.color: horloge.face
                }
            }
        }
    }
}
