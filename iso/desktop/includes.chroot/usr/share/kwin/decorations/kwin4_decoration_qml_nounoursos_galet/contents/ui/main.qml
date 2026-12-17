// Décoration NounoursOS Galet (QML pour KWin), dans l'esprit des interfaces de téléphone très arrondies :
// grands coins (18 px), barre de titre haute de la couleur de la fenêtre, titre en gras à gauche,
// boutons ronds à droite (fond qui apparaît au survol, fermer en rouge), ombre large et diffuse.
// Les couleurs suivent le schéma de couleurs actif.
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
    readonly property bool sombre: (0.2126 * barColor.r + 0.7152 * barColor.g + 0.0722 * barColor.b) < 0.45
    readonly property int rayon: maxi ? 0 : 18
    readonly property int ombre: maxi ? 0 : 36
    readonly property int hauteurTitre: 38

    // Ombre large et diffuse, centrée (pas de décalage marqué : les cartes « flottent »)
    Repeater {
        model: 18
        Rectangle {
            visible: !root.maxi
            readonly property int pas: 18 - index
            x: root.ombre - pas * 2 + 1
            y: root.ombre - pas * 2 + (root.actif ? 8 : 4)
            width: parent.width - 2 * x
            height: parent.height - y - root.ombre + pas * 2 - 2
            radius: root.rayon + pas * 2
            color: "transparent"
            border.width: 2
            border.color: Qt.rgba(0, 0, 0, root.actif ? 0.010 + index * 0.0036 : 0.006 + index * 0.0018)
        }
    }

    Rectangle {
        id: cadre
        x: root.maxi ? 0 : root.ombre
        y: root.maxi ? 0 : root.ombre
        width: parent.width - 2 * x
        height: parent.height - 2 * y
        radius: root.rayon
        color: root.barColor
        border.width: root.maxi ? 0 : 1
        border.color: root.sombre ? Qt.rgba(1, 1, 1, root.actif ? 0.10 : 0.06)
                                  : Qt.rgba(0, 0, 0, root.actif ? 0.10 : 0.06)
        Behavior on color { ColorAnimation { duration: 150 } }

        Item {
            id: titre
            anchors { left: parent.left; right: parent.right; top: parent.top }
            height: root.hauteurTitre
            ButtonGroup {
                id: groupeGauche
                spacing: 4
                explicitSpacer: 12
                minimizeButton: minimizeComp; maximizeButton: maximizeComp; closeButton: closeComp
                keepBelowButton: autreComp; keepAboveButton: autreComp; helpButton: autreComp
                shadeButton: autreComp; allDesktopsButton: autreComp; menuButton: menuComp; appMenuButton: autreComp
                buttons: options.titleButtonsLeft
                anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
                height: 28
            }
            Text {
                anchors { left: groupeGauche.right; right: groupeDroit.left; verticalCenter: parent.verticalCenter
                          leftMargin: groupeGauche.width > 0 ? 10 : 18; rightMargin: 12 }
                text: decoration.client.caption
                color: Qt.rgba(root.textColor.r, root.textColor.g, root.textColor.b, root.actif ? 0.92 : 0.45)
                font.family: options.titleFont.family
                font.pointSize: options.titleFont.pointSize > 0 ? options.titleFont.pointSize + 0.5 : 10.5
                font.weight: Font.Bold
                horizontalAlignment: Text.AlignLeft
                elide: Text.ElideRight
                textFormat: Text.PlainText
                renderType: Text.NativeRendering
            }
            ButtonGroup {
                id: groupeDroit
                spacing: 4
                explicitSpacer: 12
                minimizeButton: minimizeComp; maximizeButton: maximizeComp; closeButton: closeComp
                keepBelowButton: autreComp; keepAboveButton: autreComp; helpButton: autreComp
                shadeButton: autreComp; allDesktopsButton: autreComp; menuButton: menuComp; appMenuButton: autreComp
                buttons: options.titleButtonsRight
                anchors { right: parent.right; rightMargin: 8; verticalCenter: parent.verticalCenter }
                height: 28
            }
        }
    }

    // Zone « barre de titre » donnée à KWin (déplacer, double-clic, menu) : voir la décoration NounoursOS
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
    Component { id: menuComp; MenuButton { width: 28; height: 28 } }

    Component.onCompleted: {
        borders.setBorders(1);
        borders.setTitle(root.hauteurTitre + 1);
        maximizedBorders.setTitle(root.hauteurTitre);
        extendedBorders.setAllBorders(6);
        padding.setAllBorders(36);
    }
}
