// Centre de contrôle NounoursOS : contenu du panneau (autonome, testable sans Plasma).
import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import QtQuick.Controls as QQC2

Item {
    id: cc
    property var etat: ({})
    property color accent: "#D98A3F"
    property color texte: "#2A1B3D"
    property color fond: "#F4EFEA"
    readonly property color carte: Qt.rgba(texte.r, texte.g, texte.b, 0.07)
    // Thème Galet : allure du volet rapide de One UI (boutons ronds légendés, glissières épaisses en pilule)
    readonly property bool galet: etat.pack === "galet"
    readonly property int rayon: galet ? 26 : 18
    signal commande(string args)

    implicitWidth: 380
    implicitHeight: colonne.implicitHeight + 24

    component Tuile: Rectangle {
        id: t
        property string titre
        property string sousTitre
        property string glyphe
        property bool actif: false
        property bool disponible: true
        signal bascule()
        visible: disponible
        Layout.fillWidth: true
        Layout.preferredHeight: 64
        radius: 18
        color: actif ? cc.accent : cc.carte
        Behavior on color { ColorAnimation { duration: 160 } }
        RowLayout {
            anchors { fill: parent; leftMargin: 12; rightMargin: 10 }
            spacing: 10
            Rectangle {
                Layout.preferredWidth: 32; Layout.preferredHeight: 32; radius: 16
                color: t.actif ? Qt.rgba(1, 1, 1, 0.25) : Qt.rgba(cc.texte.r, cc.texte.g, cc.texte.b, 0.10)
                Kirigami.Icon { anchors.centerIn: parent; width: 18; height: 18
                                source: "file:///usr/share/nounoursos/symboles/" + t.glyphe + ".svg"
                                isMask: true; color: t.actif ? "white" : cc.texte }
            }
            ColumnLayout {
                spacing: 0
                Layout.fillWidth: true
                Text { text: t.titre; font.pixelSize: 13; font.weight: Font.DemiBold
                       color: t.actif ? "white" : cc.texte; elide: Text.ElideRight; Layout.fillWidth: true }
                Text { text: t.sousTitre; visible: text !== ""; font.pixelSize: 11; elide: Text.ElideRight
                       Layout.fillWidth: true
                       color: t.actif ? Qt.rgba(1, 1, 1, 0.85) : Qt.rgba(cc.texte.r, cc.texte.g, cc.texte.b, 0.6) }
            }
        }
        MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: t.bascule() }
    }

    component Glissiere: RowLayout {
        id: g
        property string glyphe
        property string titre
        property int valeur: 0
        signal change(int v)
        spacing: 10
        Kirigami.Icon { source: "file:///usr/share/nounoursos/symboles/" + g.glyphe + ".svg"; isMask: true
                        color: cc.texte; Layout.preferredWidth: 18; Layout.preferredHeight: 18 }
        ColumnLayout {
            spacing: 0
            Layout.fillWidth: true
            Text { text: g.titre; font.pixelSize: 12; font.weight: Font.DemiBold; color: cc.texte }
            QQC2.Slider {
                id: s
                Layout.fillWidth: true
                from: 0; to: 100; stepSize: 1
                value: g.valeur
                onMoved: minuteur.restart()
                Timer { id: minuteur; interval: 120; onTriggered: g.change(Math.round(s.value)) }
            }
        }
        Text { text: Math.round(s.value) + " %"; font.pixelSize: 11; Layout.preferredWidth: 38
               color: Qt.rgba(cc.texte.r, cc.texte.g, cc.texte.b, 0.6) }
    }

    component Rond: ColumnLayout {
        id: rd
        property string titre
        property string glyphe
        property bool actif: false
        property bool disponible: true
        signal bascule()
        visible: disponible
        spacing: 6
        Layout.fillWidth: true
        Rectangle {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 54; Layout.preferredHeight: 54; radius: 27
            color: rd.actif ? cc.accent : cc.carte
            Behavior on color { ColorAnimation { duration: 160 } }
            Kirigami.Icon { anchors.centerIn: parent; width: 22; height: 22
                            source: "file:///usr/share/nounoursos/symboles/" + rd.glyphe + ".svg"
                            isMask: true; color: rd.actif ? "white" : cc.texte }
            MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: rd.bascule() }
        }
        Text { text: rd.titre; font.pixelSize: 11; color: cc.texte; elide: Text.ElideRight
               horizontalAlignment: Text.AlignHCenter; Layout.fillWidth: true }
    }

    component Pilule: Rectangle {
        id: pl
        property string glyphe
        property int valeur: 0
        property real v: valeur
        signal change(int v)
        onValeurChanged: if (!zone.pressed) v = valeur
        Layout.fillWidth: true
        Layout.preferredHeight: 42
        radius: 21
        color: Qt.rgba(cc.texte.r, cc.texte.g, cc.texte.b, 0.10)
        Rectangle {
            width: Math.max(parent.height, parent.width * pl.v / 100); height: parent.height
            radius: parent.radius; color: cc.accent
        }
        Kirigami.Icon { x: 13; anchors.verticalCenter: parent.verticalCenter; width: 18; height: 18
                        source: "file:///usr/share/nounoursos/symboles/" + pl.glyphe + ".svg"
                        isMask: true; color: "white" }
        Text { anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
               text: Math.round(pl.v) + " %"; font.pixelSize: 11; font.weight: Font.DemiBold
               color: pl.v > 88 ? "white" : Qt.rgba(cc.texte.r, cc.texte.g, cc.texte.b, 0.65) }
        MouseArea {
            id: zone
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            function suivre(x) { pl.v = Math.max(0, Math.min(100, x / width * 100)); minuteurP.restart() }
            onPressed: (m) => suivre(m.x)
            onPositionChanged: (m) => { if (pressed) suivre(m.x) }
        }
        Timer { id: minuteurP; interval: 120; onTriggered: pl.change(Math.round(pl.v)) }
    }

    ColumnLayout {
        id: colonne
        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
        spacing: 10

        GridLayout {
            visible: cc.galet
            columns: 3
            columnSpacing: 8; rowSpacing: 12
            Layout.fillWidth: true
            Layout.topMargin: 4
            Rond {
                titre: cc.etat.wifi && cc.etat.ssid ? cc.etat.ssid : "Wi-Fi"; glyphe: "wifi"
                disponible: cc.etat.wifi !== null && cc.etat.wifi !== undefined
                actif: !!cc.etat.wifi
                onBascule: cc.commande("wifi " + (actif ? "off" : "on"))
            }
            Rond {
                titre: "Bluetooth"; glyphe: "bluetooth"
                disponible: cc.etat.bluetooth !== null && cc.etat.bluetooth !== undefined
                actif: !!cc.etat.bluetooth
                onBascule: cc.commande("bluetooth " + (actif ? "off" : "on"))
            }
            Rond {
                titre: "Ne pas déranger"; glyphe: "lune"
                actif: !!cc.etat.ndp
                onBascule: cc.commande("ndp " + (cc.etat.ndp_seul ? "off" : "on"))
            }
            Rond {
                titre: "Mode sombre"; glyphe: "apparence"
                actif: !!cc.etat.sombre
                onBascule: cc.commande("sombre " + (actif ? "off" : "on"))
            }
            Rond { titre: "Capture"; glyphe: "capture"; onBascule: cc.commande("capture") }
            Rond { titre: "Paramètres"; glyphe: "engrenage"; onBascule: cc.commande("parametres") }
        }

        GridLayout {
            visible: !cc.galet
            columns: 2
            columnSpacing: 8; rowSpacing: 8
            Layout.fillWidth: true
            Tuile {
                titre: "Wi-Fi"; glyphe: "wifi"
                disponible: cc.etat.wifi !== null && cc.etat.wifi !== undefined
                actif: !!cc.etat.wifi
                sousTitre: cc.etat.wifi ? (cc.etat.ssid || "Non connecté") : "Désactivé"
                onBascule: cc.commande("wifi " + (actif ? "off" : "on"))
            }
            Tuile {
                titre: "Bluetooth"; glyphe: "bluetooth"
                disponible: cc.etat.bluetooth !== null && cc.etat.bluetooth !== undefined
                actif: !!cc.etat.bluetooth
                sousTitre: actif ? "Activé" : "Désactivé"
                onBascule: cc.commande("bluetooth " + (actif ? "off" : "on"))
            }
            Tuile {
                titre: "Ne pas déranger"; glyphe: "lune"
                actif: !!cc.etat.ndp
                sousTitre: cc.etat.mode ? "Via le mode" : (actif ? "Notifications coupées" : "")
                onBascule: cc.commande("ndp " + (cc.etat.ndp_seul ? "off" : "on"))
            }
            Tuile {
                titre: "Mode sombre"; glyphe: "apparence"
                actif: !!cc.etat.sombre
                sousTitre: actif ? "Activé" : "Désactivé"
                onBascule: cc.commande("sombre " + (actif ? "off" : "on"))
            }
        }

        // Modes Concentration
        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: modes.implicitHeight + 20
            radius: cc.rayon
            color: cc.carte
            ColumnLayout {
                id: modes
                anchors { fill: parent; margins: 10 }
                spacing: 8
                Text { text: "Concentration"; font.pixelSize: 12; font.weight: Font.DemiBold; color: cc.texte }
                RowLayout {
                    spacing: 6
                    Layout.fillWidth: true
                    Repeater {
                        model: cc.etat.modes || []
                        delegate: Rectangle {
                            required property var modelData
                            readonly property bool actif: cc.etat.mode === modelData[0]
                            Layout.fillWidth: true
                            Layout.preferredHeight: 34
                            radius: cc.galet ? 17 : 12
                            color: actif ? cc.accent : Qt.rgba(cc.texte.r, cc.texte.g, cc.texte.b, 0.08)
                            Text {
                                anchors.centerIn: parent
                                text: modelData[1]
                                font.pixelSize: 12; font.weight: actif ? Font.DemiBold : Font.Normal
                                color: actif ? "white" : cc.texte
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: cc.commande("mode " + (parent.actif ? "aucun" : modelData[0]))
                            }
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: glissieres.implicitHeight + 20
            radius: cc.rayon
            color: cc.galet ? "transparent" : cc.carte
            visible: cc.etat.volume !== null || cc.etat.luminosite !== null
            ColumnLayout {
                id: glissieres
                anchors { fill: parent; margins: cc.galet ? 0 : 10 }
                spacing: cc.galet ? 10 : 4
                Pilule {
                    visible: cc.galet && cc.etat.luminosite !== null && cc.etat.luminosite !== undefined
                    glyphe: "soleil"
                    valeur: cc.etat.luminosite || 0
                    onChange: (v) => cc.commande("luminosite " + v)
                }
                Pilule {
                    visible: cc.galet && cc.etat.volume !== null && cc.etat.volume !== undefined
                    glyphe: cc.etat.muet ? "son-muet" : "son"
                    valeur: cc.etat.volume || 0
                    onChange: (v) => cc.commande("volume " + v)
                }
                Glissiere {
                    Layout.fillWidth: true
                    visible: !cc.galet && cc.etat.volume !== null && cc.etat.volume !== undefined
                    glyphe: cc.etat.muet ? "son-muet" : "son"; titre: "Son"
                    valeur: cc.etat.volume || 0
                    onChange: (v) => cc.commande("volume " + v)
                }
                Glissiere {
                    Layout.fillWidth: true
                    visible: !cc.galet && cc.etat.luminosite !== null && cc.etat.luminosite !== undefined
                    glyphe: "soleil"; titre: "Luminosité"
                    valeur: cc.etat.luminosite || 0
                    onChange: (v) => cc.commande("luminosite " + v)
                }
            }
        }

        RowLayout {
            visible: !cc.galet
            spacing: 8
            Layout.fillWidth: true
            Tuile {
                titre: "Capture"; glyphe: "capture"; Layout.preferredHeight: 46
                onBascule: cc.commande("capture")
            }
            Tuile {
                titre: "Paramètres"; glyphe: "engrenage"; Layout.preferredHeight: 46
                onBascule: cc.commande("parametres")
            }
        }
    }
}
