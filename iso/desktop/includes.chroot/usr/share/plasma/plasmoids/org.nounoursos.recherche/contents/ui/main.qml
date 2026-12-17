// Loupe de la barre de menus (comme Spotlight) : ouvre la recherche NounoursOS (KRunner, Alt+Espace).
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    toolTipMainText: "Rechercher"
    toolTipSubText: "Applications, réglages, fichiers et calculs (Alt+Espace)"

    P5Support.DataSource {
        id: exe
        engine: "executable"
        connectedSources: []
        onNewData: (source) => disconnectSource(source)
    }

    fullRepresentation: MouseArea {
        Layout.minimumWidth: Kirigami.Units.iconSizes.smallMedium
        Layout.preferredWidth: Kirigami.Units.iconSizes.smallMedium + Kirigami.Units.smallSpacing * 2
        hoverEnabled: true
        onClicked: exe.connectSource("gdbus call --session --dest org.kde.krunner --object-path /App "
                                     + "--method org.kde.krunner.App.toggleDisplay")
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Kirigami.Units.iconSizes.small; height: width
            source: "search"
            isMask: true
            color: Kirigami.Theme.textColor
            active: parent.containsMouse
        }
    }
}
