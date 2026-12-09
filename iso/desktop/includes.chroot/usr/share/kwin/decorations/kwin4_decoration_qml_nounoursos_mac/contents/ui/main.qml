// Décoration NounoursOS Mac (QML pour KWin) : barre de titre fine de la couleur de la fenêtre (fenêtre
// « unifiée »), feux tricolores à gauche, titre centré en demi-gras, coins arrondis, grande ombre douce
// qui s'affaiblit quand la fenêtre n'est pas active. Les couleurs suivent le schéma de couleurs actif.
import QtQuick
import org.kde.kwin.decoration

Decoration {
    id: root
    alpha: true
    DecorationOptions { id: options; deco: decoration }
    readonly property bool maxi: decoration.client.maximized
    readonly property bool actif: decoration.client.active
    readonly property color barColor: options.titleBarColor
    readonly property color textColor: options.fontColor
    readonly property color accent: options.titleBarColor
    readonly property bool sombre: (0.2126 * barColor.r + 0.7152 * barColor.g + 0.0722 * barColor.b) < 0.45
    readonly property int rayon: maxi ? 0 : 10
    readonly property int ombre: maxi ? 0 : 34
    readonly property int hauteurTitre: 28
    property bool survolBoutons: zoneBoutonsG.containsMouse || zoneBoutonsD.containsMouse

    // Grande ombre douce, décalée vers le bas (plus marquée pour la fenêtre active)
    Repeater {
        model: 16
        Rectangle {
            visible: !root.maxi
            readonly property int pas: 16 - index
            x: root.ombre - pas * 2 + 1
            y: root.ombre - pas * 2 + (root.actif ? 12 : 6)
            width: parent.width - 2 * x
            height: parent.height - y - root.ombre + pas * 2 - 2
            radius: root.rayon + pas * 2
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(0, 0, 0, root.actif ? 0.012 + index * 0.0042 : 0.008 + index * 0.0022)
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
        // Liseré : sombre et discret en clair, clair à l'intérieur en sombre (comme sur un Mac)
        border.width: root.maxi ? 0 : 1
        border.color: root.sombre ? Qt.rgba(1, 1, 1, root.actif ? 0.14 : 0.09)
                                  : Qt.rgba(0, 0, 0, root.actif ? 0.22 : 0.14)
        Behavior on color { ColorAnimation { duration: 150 } }

        Item {
            id: titre
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: root.hauteurTitre
            ButtonGroup {
                id: groupeGauche
                spacing: 8
                explicitSpacer: 12
                minimizeButton: minimizeComp; maximizeButton: maximizeComp; closeButton: closeComp
                keepBelowButton: autreComp; keepAboveButton: autreComp; helpButton: autreComp
                shadeButton: autreComp; allDesktopsButton: autreComp; menuButton: menuComp; appMenuButton: autreComp
                buttons: options.titleButtonsLeft
                anchors { left: parent.left; leftMargin: 8; top: parent.top; topMargin: Math.round((root.hauteurTitre - height) / 2) }
                height: 14
                MouseArea { id: zoneBoutonsG; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
            }
            Text {
                // Titre centré sur la fenêtre (et non entre les boutons), raccourci au milieu si trop long
                readonly property int marge: Math.max(groupeGauche.width, groupeDroit.width) + 24
                anchors { left: parent.left; right: parent.right; verticalCenter: parent.verticalCenter
                          leftMargin: marge; rightMargin: marge }
                text: decoration.client.caption
                color: Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, root.actif ? 0.86 : 0.42)
                font.family: options.titleFont.family
                font.pointSize: options.titleFont.pointSize > 0 ? options.titleFont.pointSize : 10
                font.weight: Font.DemiBold
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideMiddle
                textFormat: Text.PlainText
                renderType: Text.NativeRendering
            }
            ButtonGroup {
                id: groupeDroit
                spacing: 8
                explicitSpacer: 12
                minimizeButton: minimizeComp; maximizeButton: maximizeComp; closeButton: closeComp
                keepBelowButton: autreComp; keepAboveButton: autreComp; helpButton: autreComp
                shadeButton: autreComp; allDesktopsButton: autreComp; menuButton: menuComp; appMenuButton: autreComp
                buttons: options.titleButtonsRight
                anchors { right: parent.right; rightMargin: 8; top: parent.top; topMargin: Math.round((root.hauteurTitre - height) / 2) }
                height: 14
                MouseArea { id: zoneBoutonsD; anchors.fill: parent; hoverEnabled: true; acceptedButtons: Qt.NoButton }
            }
        }
    }

    // Zone « barre de titre » donnée à KWin (déplacer, double-clic, menu) : voir la décoration NounoursOS,
    // Aurorae ne retranche pas la marge de l'ombre.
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
    Component { id: menuComp; MenuButton { width: 14; height: 14 } }

    Component.onCompleted: {
        borders.setBorders(1);
        borders.setTitle(root.hauteurTitre + 1);
        maximizedBorders.setTitle(root.hauteurTitre);
        extendedBorders.setAllBorders(6);
        padding.setAllBorders(34);
    }
}
