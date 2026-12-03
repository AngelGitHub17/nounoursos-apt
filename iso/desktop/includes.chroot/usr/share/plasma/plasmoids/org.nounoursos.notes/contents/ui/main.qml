// Note adhésive NounoursOS : texte gardé dans la configuration du widget, couleur au clic droit.
import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    preferredRepresentation: fullRepresentation

    function choisir(c) { Plasmoid.configuration.couleur = c }
    Plasmoid.contextualActions: [
        PlasmaCore.Action { text: "Miel"; onTriggered: root.choisir("miel") },
        PlasmaCore.Action { text: "Menthe"; onTriggered: root.choisir("menthe") },
        PlasmaCore.Action { text: "Ciel"; onTriggered: root.choisir("ciel") },
        PlasmaCore.Action { text: "Lavande"; onTriggered: root.choisir("lavande") },
        PlasmaCore.Action { text: "Rose"; onTriggered: root.choisir("rose") },
        PlasmaCore.Action { text: "Papier"; onTriggered: root.choisir("papier") },
        PlasmaCore.Action { isSeparator: true },
        PlasmaCore.Action { text: "Texte plus grand"; icon.name: "zoom-in"
                            onTriggered: Plasmoid.configuration.taille = Math.min(28, Plasmoid.configuration.taille + 2) },
        PlasmaCore.Action { text: "Texte plus petit"; icon.name: "zoom-out"
                            onTriggered: Plasmoid.configuration.taille = Math.max(11, Plasmoid.configuration.taille - 2) }
    ]

    fullRepresentation: Note {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 14
        Layout.preferredHeight: Kirigami.Units.gridUnit * 13
        Layout.minimumWidth: Kirigami.Units.gridUnit * 8
        Layout.minimumHeight: Kirigami.Units.gridUnit * 6
        texte: Plasmoid.configuration.texte
        couleur: Plasmoid.configuration.couleur
        taille: Plasmoid.configuration.taille
        onModifie: (t) => Plasmoid.configuration.texte = t
    }
}
