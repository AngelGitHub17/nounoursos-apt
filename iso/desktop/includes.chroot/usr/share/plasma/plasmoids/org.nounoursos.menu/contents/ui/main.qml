// Menu NounoursOS (à la place du menu K) : l'ourson en haut à gauche.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    toolTipMainText: "NounoursOS"
    toolTipSubText: "Menu de l'ourson"
    preferredRepresentation: compactRepresentation

    P5Support.DataSource {
        id: exe
        engine: "executable"
        connectedSources: []
        onNewData: (source, data) => {
            if (source === "id -un") root.utilisateur = data["stdout"].trim()
            disconnectSource(source)
        }
    }
    property string utilisateur: ""
    Component.onCompleted: exe.connectSource("id -un")
    function lancer(cmd) { root.expanded = false; exe.connectSource(cmd) }
    readonly property string logout: "gdbus call --session --dest org.kde.LogoutPrompt --object-path /LogoutPrompt --method org.kde.LogoutPrompt."

    compactRepresentation: MouseArea {
        Layout.minimumWidth: Kirigami.Units.iconSizes.smallMedium
        hoverEnabled: true
        onClicked: root.expanded = !root.expanded
        // Dans une barre en haut de l'écran (disposition Mac) : ourson d'une seule couleur, comme la pomme
        readonly property bool enHaut: Plasmoid.location === PlasmaCore.Types.TopEdge
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.min(parent.width, parent.height) * (parent.enHaut ? 0.7 : 0.86); height: width
            source: parent.enHaut ? "nounoursos-symbolic" : "nounoursos"
            isMask: parent.enHaut
            color: Kirigami.Theme.textColor
            active: parent.containsMouse || root.expanded
        }
    }

    fullRepresentation: ColumnLayout {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 15
        Layout.minimumWidth: Kirigami.Units.gridUnit * 13
        spacing: 0
        component Entree: QQC2.ItemDelegate {
            property string icone
            property string commande
            property string raccourci: ""
            Layout.fillWidth: true
            implicitHeight: Kirigami.Units.gridUnit * 1.8
            onClicked: root.lancer(commande)
            contentItem: RowLayout {
                spacing: Kirigami.Units.smallSpacing * 2
                Kirigami.Icon { source: icone; Layout.preferredWidth: Kirigami.Units.iconSizes.small; Layout.preferredHeight: width }
                QQC2.Label { text: parent.parent.text; Layout.fillWidth: true; elide: Text.ElideRight }
                QQC2.Label { text: raccourci; opacity: 0.5; visible: raccourci !== "" }
            }
        }
        component Trait: Rectangle {
            Layout.fillWidth: true; Layout.topMargin: 4; Layout.bottomMargin: 4
            implicitHeight: 1; color: Kirigami.Theme.textColor; opacity: 0.12
        }
        Entree { text: "À propos de cet ordinateur"; icone: "nounoursos"; commande: "nounoursos-parametres apropos" }
        Trait {}
        Entree { text: "Paramètres…"; icone: "preferences-system"; commande: "nounoursos-parametres" }
        Entree { text: "Magasin NounoursOS…"; icone: "nounoursos-magasin"; commande: "nounoursos-magasin" }
        Entree { text: "Toutes les applis"; icone: "nounoursos-lanceur"; commande: "nounoursos-lanceur"; raccourci: "Meta+A" }
        Entree { text: "Centre de jeux"; icone: "applications-games"; commande: "nounoursos-jeux" }
        Trait {}
        Entree { text: "Forcer à quitter…"; icone: "process-stop"; commande: "gdbus call --session --dest org.kde.KWin --object-path /KWin --method org.kde.KWin.killWindow" }
        Trait {}
        Entree { text: "Suspendre"; icone: "system-suspend"; commande: "systemctl suspend" }
        Entree { text: "Redémarrer…"; icone: "system-reboot"; commande: root.logout + "promptReboot" }
        Entree { text: "Éteindre…"; icone: "system-shutdown"; commande: root.logout + "promptShutDown" }
        Trait {}
        Entree { text: "Verrouiller l'écran"; icone: "system-lock-screen"; commande: "loginctl lock-session"; raccourci: "Meta+L" }
        Entree { text: "Fermer la session" + (root.utilisateur ? " de " + root.utilisateur : "") + "…"; icone: "system-log-out"; commande: root.logout + "promptLogout" }
    }
}
