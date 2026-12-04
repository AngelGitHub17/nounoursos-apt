import QtQuick

Rectangle {
    id: racine
    color: "black"
    property var images: []
    property string style: "photos"
    property bool heure: true
    property int depart: 0

    // ---------------------------------------------------------------- Photos
    Item {
        id: photos
        anchors.fill: parent
        visible: racine.style === "photos" && racine.images.length > 0
        property int index: racine.depart
        property bool surA: true

        component Couche: Image {
            anchors.fill: parent
            fillMode: Image.PreserveAspectCrop
            asynchronous: true
            cache: false
            smooth: true
            sourceSize: Qt.size(racine.width * 1.1, racine.height * 1.1)
            opacity: 0
            property real depuis: 1.0
            property real vers: 1.07
            Behavior on opacity { NumberAnimation { duration: 2600; easing.type: Easing.InOutQuad } }
            NumberAnimation on scale { id: zoom; running: false; duration: 16000; from: depuis; to: vers }
            function montrer() {
                // Point d'ancrage du zoom au hasard, pour que chaque image bouge différemment
                transformOrigin = [Item.TopLeft, Item.TopRight, Item.BottomLeft, Item.BottomRight,
                                   Item.Center][Math.floor(Math.random() * 5)]
                var avant = Math.random() < 0.5
                depuis = avant ? 1.0 : 1.07
                vers = avant ? 1.07 : 1.0
                zoom.restart()
                opacity = 1
            }
        }
        Couche { id: a }
        Couche { id: b }

        function suivante() {
            if (racine.images.length === 0) return
            var arrivee = surA ? b : a
            arrivee.source = racine.images[index % racine.images.length]
            index += 1
        }
        Connections {
            target: a
            function onStatusChanged() { if (a.status === Image.Ready && !photos.surA) { a.montrer(); b.opacity = 0 } }
        }
        Connections {
            target: b
            function onStatusChanged() { if (b.status === Image.Ready && photos.surA) { b.montrer(); a.opacity = 0 } }
        }
        Timer {
            interval: 11000; repeat: true; running: photos.visible
            onTriggered: { photos.surA = !photos.surA; photos.suivante() }
        }
        Component.onCompleted: { surA = false; suivante() }

        // Lisibilité de l'heure : léger voile en bas à gauche, sans effet décoratif
        Rectangle {
            visible: racine.heure
            anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
            height: parent.height * 0.5
            gradient: Gradient {
                orientation: Gradient.Vertical
                GradientStop { position: 0.0; color: "transparent" }
                GradientStop { position: 0.55; color: Qt.rgba(0, 0, 0, 0.12) }
                GradientStop { position: 1.0; color: Qt.rgba(0, 0, 0, 0.42) }
            }
        }
        Column {
            visible: racine.heure
            anchors { left: parent.left; bottom: parent.bottom; leftMargin: racine.height * 0.07;
                      bottomMargin: racine.height * 0.075 }
            spacing: racine.height * 0.004
            Text {
                text: horloge.heure
                color: "white"
                font { family: "Inter"; weight: Font.Light; pixelSize: Math.round(racine.height * 0.105);
                       features: { "tnum": 1 } }
            }
            Text {
                text: horloge.date
                color: Qt.rgba(1, 1, 1, 0.82)
                leftPadding: racine.height * 0.006
                font { family: "Inter"; weight: Font.Normal; pixelSize: Math.round(racine.height * 0.026) }
            }
        }
    }

    // ---------------------------------------------------------------- Horloge
    Item {
        id: grandeHorloge
        anchors.fill: parent
        visible: racine.style === "horloge" || (racine.style === "photos" && racine.images.length === 0)
        Column {
            id: bloc
            spacing: racine.height * 0.01
            x: (racine.width - width) / 2
            y: (racine.height - height) / 2
            Behavior on x { NumberAnimation { duration: 6000; easing.type: Easing.InOutSine } }
            Behavior on y { NumberAnimation { duration: 6000; easing.type: Easing.InOutSine } }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: horloge.heure
                color: "#EDE6DC"
                font { family: "Inter"; weight: Font.ExtraLight; pixelSize: Math.round(racine.height * 0.2);
                       features: { "tnum": 1 } }
            }
            Text {
                anchors.horizontalCenter: parent.horizontalCenter
                text: horloge.date
                color: "#8E8799"
                font { family: "Inter"; weight: Font.Normal; pixelSize: Math.round(racine.height * 0.028) }
            }
        }
        // Toutes les minutes, l'heure glisse ailleurs : rien ne reste au même endroit
        Timer {
            interval: 60000; repeat: true; running: grandeHorloge.visible
            onTriggered: {
                bloc.x = (racine.width - bloc.width) * (0.15 + Math.random() * 0.7)
                bloc.y = (racine.height - bloc.height) * (0.15 + Math.random() * 0.7)
            }
        }
    }

    // ---------------------------------------------------------------- Heure commune
    QtObject {
        id: horloge
        property string heure: ""
        property string date: ""
        function maj() {
            var d = new Date()
            heure = d.toLocaleTimeString(Qt.locale("fr_FR"), "HH:mm")
            var j = d.toLocaleDateString(Qt.locale("fr_FR"), "dddd d MMMM")
            date = j.charAt(0).toUpperCase() + j.slice(1)
        }
    }
    Timer { interval: 1000; repeat: true; running: true; triggeredOnStart: true; onTriggered: horloge.maj() }
}
