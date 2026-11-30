// Décoration des fenêtres NounoursOS (QML pour KWin) : barre de titre aux couleurs du thème,
// coins arrondis, boutons ronds, ombre douce. Les couleurs suivent le schéma de couleurs actif.
import QtQuick
import org.kde.kwin.decoration

Decoration {
    id: root
    alpha: true
    DecorationOptions { id: options; deco: decoration }
    readonly property bool maxi: decoration.client.maximized
    readonly property color barColor: options.titleBarColor
    readonly property color textColor: options.fontColor
    readonly property color accent: options.titleBarColor
    readonly property int rayon: maxi ? 0 : 11
    readonly property int ombre: maxi ? 0 : 22
    readonly property int hauteurTitre: 36
    property bool survolBoutons: zoneBoutonsG.containsMouse || zoneBoutonsD.containsMouse

    // Ombre douce (dans la marge « padding »)
    Repeater {
        model: 10
        Rectangle {
            visible: !root.maxi
            x: root.ombre - (10 - index) * 2 + 1
            y: root.ombre - (10 - index) * 2 + 6
            width: parent.width - 2 * x
            height: parent.height - y - root.ombre + (10 - index) * 2 + 2
            radius: root.rayon + (10 - index) * 2
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(0, 0, 0, decoration.client.active ? 0.035 + index * 0.004 : 0.02 + index * 0.002)
        }
    }

    // Cadre de la fenêtre
    Rectangle {
        id: cadre
        x: root.maxi ? 0 : root.ombre
        y: root.maxi ? 0 : root.ombre
        width: parent.width - 2 * x
        height: parent.height - 2 * y
        radius: root.rayon
        color: root.barColor
        border.width: root.maxi ? 0 : 1
        border.color: Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, decoration.client.active ? 0.16 : 0.10)
        Behavior on color { ColorAnimation { duration: 150 } }

        Item {
            id: titre
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: root.hauteurTitre
            ButtonGroup {
                id: groupeGauche
                spacing: 0
                explicitSpacer: 14
                minimizeButton: minimizeComp; maximizeButton: maximizeComp; closeButton: closeComp
                keepBelowButton: autreComp; keepAboveButton: autreComp; helpButton: autreComp
                shadeButton: autreComp; allDesktopsButton: autreComp; menuButton: menuComp; appMenuButton: autreComp
                buttons: options.titleButtonsLeft
                anchors { left: parent.left; leftMargin: 8; top: parent.top; topMargin: Math.round((root.hauteurTitre - height) / 2) }
                height: 22
                MouseArea { id: zoneBoutonsG; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
            }
            Text {
                anchors { left: groupeGauche.right; right: groupeDroit.left; verticalCenter: parent.verticalCenter
                          leftMargin: 10; rightMargin: 10 }
                text: decoration.client.caption
                color: Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, decoration.client.active ? 0.92 : 0.55)
                font: options.titleFont
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideMiddle
                textFormat: Text.PlainText
                renderType: Text.NativeRendering
            }
            ButtonGroup {
                id: groupeDroit
                spacing: 0
                explicitSpacer: 14
                minimizeButton: minimizeComp; maximizeButton: maximizeComp; closeButton: closeComp
                keepBelowButton: autreComp; keepAboveButton: autreComp; helpButton: autreComp
                shadeButton: autreComp; allDesktopsButton: autreComp; menuButton: menuComp; appMenuButton: autreComp
                buttons: options.titleButtonsRight
                anchors { right: parent.right; rightMargin: 8; top: parent.top; topMargin: Math.round((root.hauteurTitre - height) / 2) }
                height: 22
                MouseArea { id: zoneBoutonsD; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
            }
        }
    }

    // Zone « barre de titre » donnée à KWin (déplacer, double-clic, menu). Aurorae ne retranche pas la
    // marge de l'ombre (padding) : on place donc cette zone décalée d'autant, sinon KWin croit que la
    // barre de titre est plus bas et un clic sur la vraie barre redimensionne la fenêtre au lieu de la déplacer.
    Item {
        id: zoneTitre
        x: 0
        y: 0
        width: cadre.width
        height: root.hauteurTitre
        Component.onCompleted: decoration.installTitleItem(zoneTitre)
    }

    Component { id: closeComp; Bouton { buttonType: DecorationOptions.DecorationButtonClose } }
    Component { id: minimizeComp; Bouton { buttonType: DecorationOptions.DecorationButtonMinimize } }
    Component { id: maximizeComp; Bouton { objectName: "maximizeButton"; buttonType: DecorationOptions.DecorationButtonMaximizeRestore } }
    Component { id: autreComp; Bouton { buttonType: DecorationOptions.DecorationButtonKeepAbove } }
    Component { id: menuComp; MenuButton { width: 22; height: 22 } }

    Component.onCompleted: {
        borders.setBorders(1);
        borders.setTitle(root.hauteurTitre + 1);
        maximizedBorders.setTitle(root.hauteurTitre);
        extendedBorders.setAllBorders(5);
        padding.setAllBorders(22);
    }
}
