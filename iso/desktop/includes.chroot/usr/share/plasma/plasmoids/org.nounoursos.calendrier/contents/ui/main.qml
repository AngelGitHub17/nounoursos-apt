// Calendrier du mois en tuile pour le bureau (disposition Mac). Clic : ouvre l'agenda de NounoursOS si présent.
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation
    readonly property color fond: Kirigami.Theme.backgroundColor
    fullRepresentation: Calendrier {
        sombre: (0.2126 * root.fond.r + 0.7152 * root.fond.g + 0.0722 * root.fond.b) < 0.5
        Layout.preferredWidth: Kirigami.Units.gridUnit * 9
        Layout.preferredHeight: Kirigami.Units.gridUnit * 9
        Layout.minimumWidth: Kirigami.Units.gridUnit * 6
        Layout.minimumHeight: Kirigami.Units.gridUnit * 6
    }
}
