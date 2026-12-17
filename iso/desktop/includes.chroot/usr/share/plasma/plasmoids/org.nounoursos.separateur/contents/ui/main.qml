// Trait fin du dock entre les applications et les dossiers / la corbeille (comme sur le Mac).
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    readonly property bool vertical: Plasmoid.formFactor === PlasmaCore.Types.Vertical
    fullRepresentation: Item {
        Layout.minimumWidth: root.vertical ? -1 : Kirigami.Units.smallSpacing * 3
        Layout.maximumWidth: root.vertical ? -1 : Layout.minimumWidth
        Layout.minimumHeight: root.vertical ? Kirigami.Units.smallSpacing * 3 : -1
        Layout.maximumHeight: root.vertical ? Layout.minimumHeight : -1
        Rectangle {
            anchors.centerIn: parent
            width: root.vertical ? parent.width * 0.62 : 1
            height: root.vertical ? 1 : parent.height * 0.62
            color: Kirigami.Theme.textColor
            opacity: 0.22
        }
    }
}
