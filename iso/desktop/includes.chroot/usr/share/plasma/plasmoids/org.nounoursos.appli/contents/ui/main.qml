// Nom de l'application au premier plan, en gras, à côté du menu de l'ourson (barre de menus du Mac).
// Un clic ouvre son menu : masquer, plein écran, quitter. Sans fenêtre au premier plan : « Bureau ».
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami
import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    TaskManager.TasksModel {
        id: taches
        groupMode: TaskManager.TasksModel.GroupDisabled
        filterByVirtualDesktop: true
        filterByActivity: true
    }
    readonly property var actif: taches.activeTask
    readonly property bool fenetre: actif && actif.valid
    readonly property string nom: {
        if (!fenetre) return "Bureau"
        const n = taches.data(actif, TaskManager.AbstractTasksModel.AppName)
        return n || taches.data(actif, Qt.DisplayRole) || "Bureau"
    }
    toolTipMainText: nom
    toolTipSubText: fenetre ? "Application au premier plan" : ""

    fullRepresentation: MouseArea {
        id: zone
        Layout.minimumWidth: texte.implicitWidth + Kirigami.Units.smallSpacing * 3
        Layout.preferredWidth: Layout.minimumWidth
        Layout.maximumWidth: Kirigami.Units.gridUnit * 14
        Layout.fillHeight: true
        hoverEnabled: true
        onClicked: if (root.fenetre) menu.popup(zone, 0, zone.height)
        Rectangle {
            anchors.fill: parent
            anchors.topMargin: Math.round(parent.height * 0.12)
            anchors.bottomMargin: anchors.topMargin
            radius: 5
            color: Kirigami.Theme.textColor
            opacity: zone.pressed || menu.visible ? 0.16 : (zone.containsMouse && root.fenetre ? 0.08 : 0)
        }
        QQC2.Label {
            id: texte
            anchors.fill: parent
            anchors.leftMargin: Kirigami.Units.smallSpacing * 1.5
            anchors.rightMargin: anchors.leftMargin
            verticalAlignment: Text.AlignVCenter
            text: root.nom
            font.weight: Font.Bold
            elide: Text.ElideRight
            textFormat: Text.PlainText
        }
        QQC2.Menu {
            id: menu
            QQC2.MenuItem { text: "Masquer " + root.nom; onTriggered: taches.requestToggleMinimized(root.actif) }
            QQC2.MenuItem { text: "Plein écran"; onTriggered: taches.requestToggleFullScreen(root.actif) }
            QQC2.MenuSeparator {}
            QQC2.MenuItem { text: "Quitter " + root.nom; onTriggered: taches.requestClose(root.actif) }
        }
    }
}
