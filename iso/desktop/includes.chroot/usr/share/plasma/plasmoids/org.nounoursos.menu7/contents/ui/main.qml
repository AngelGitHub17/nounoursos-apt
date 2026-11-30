// Menu Démarrer façon Windows 7 pour NounoursOS : un bouton rond (l'orbe), à gauche les programmes
// et la recherche, à droite le compte, les dossiers et le système, en bas « Arrêter ».
// La liste des applications vient de /usr/libexec/nounoursos/nounoursos-applis-json.
import QtQuick
import QtQuick.Layouts
import QtQuick.Controls as QQC2
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root
    toolTipMainText: "Démarrer"
    toolTipSubText: ""
    preferredRepresentation: compactRepresentation
    Plasmoid.icon: "nounoursos"

    readonly property string outil: "/usr/libexec/nounoursos/nounoursos-applis-json"
    property var applis: []
    property var frequentes: []
    property string maison: ""
    property var dossiers: ({})
    property string avatar: ""
    property string utilisateur: ""
    property bool tout: false
    property string recherche: ""

    P5Support.DataSource {
        id: exe
        engine: "executable"
        connectedSources: []
        onNewData: (source, data) => {
            if (source === root.outil) {
                try {
                    const d = JSON.parse(data["stdout"])
                    root.applis = d.applis; root.frequentes = d.frequentes; root.maison = d.maison; root.dossiers = d.dossiers; root.avatar = d.avatar
                } catch (e) { }
            } else if (source === "id -un") {
                root.utilisateur = data["stdout"].trim()
            }
            disconnectSource(source)
        }
    }
    function charger() { exe.connectSource(root.outil) }
    function lancer(cmd) { root.expanded = false; exe.connectSource(cmd) }
    function lancerAppli(id) { lancer(root.outil + " lancer '" + id.replace(/'/g, "") + "'") }
    function ouvrir(chemin) { lancer("xdg-open '" + chemin.replace(/'/g, "") + "'") }
    readonly property string session: "gdbus call --session --dest org.kde.LogoutPrompt --object-path /LogoutPrompt --method org.kde.LogoutPrompt."
    Component.onCompleted: { exe.connectSource("id -un"); charger() }
    onExpandedChanged: if (root.expanded) { root.tout = false; root.recherche = ""; root.charger() }

    function sansAccents(s) { return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase() }
    function liste() {
        if (recherche !== "") {
            const q = sansAccents(recherche)
            return applis.filter(a => sansAccents(a.nom + " " + a.mots).indexOf(q) >= 0).slice(0, 40)
        }
        if (tout) return applis
        const parId = {}
        for (const a of applis) parId[a.id] = a
        return frequentes.map(i => parId[i]).filter(a => a !== undefined)
    }

    // L'orbe : bouton rond, reflet en haut, couleur d'accent du thème
    compactRepresentation: MouseArea {
        id: orbe
        Layout.minimumWidth: Math.min(height, Kirigami.Units.gridUnit * 2.6)
        Layout.preferredWidth: Layout.minimumWidth
        hoverEnabled: true
        onClicked: root.expanded = !root.expanded
        Rectangle {
            anchors.centerIn: parent
            width: Math.min(parent.width, parent.height) * 0.92; height: width; radius: width / 2
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.lighter(Kirigami.Theme.highlightColor, orbe.containsMouse || root.expanded ? 1.55 : 1.35) }
                GradientStop { position: 0.55; color: Kirigami.Theme.highlightColor }
                GradientStop { position: 1.0; color: Qt.darker(Kirigami.Theme.highlightColor, 1.45) }
            }
            border.width: 1
            border.color: Qt.rgba(0, 0, 0, 0.35)
            Rectangle {   // reflet
                x: parent.width * 0.16; y: parent.height * 0.06
                width: parent.width * 0.68; height: parent.height * 0.42; radius: height / 2
                gradient: Gradient {
                    GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.55) }
                    GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.05) }
                }
            }
            Kirigami.Icon {
                anchors.centerIn: parent
                width: parent.width * 0.62; height: width
                source: "nounoursos"
            }
        }
    }

    fullRepresentation: RowLayout {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 27
        Layout.preferredHeight: Kirigami.Units.gridUnit * 28
        Layout.minimumWidth: Kirigami.Units.gridUnit * 24
        Layout.minimumHeight: Kirigami.Units.gridUnit * 24
        spacing: 0

        // --- Colonne de gauche : programmes et recherche ---
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            color: Kirigami.Theme.backgroundColor
            radius: 4
            border.color: Qt.rgba(0, 0, 0, 0.18)
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: Kirigami.Units.smallSpacing * 2
                spacing: Kirigami.Units.smallSpacing
                ListView {
                    id: vue
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: root.liste()
                    QQC2.ScrollBar.vertical: QQC2.ScrollBar { }
                    delegate: QQC2.ItemDelegate {
                        width: ListView.view.width
                        height: Kirigami.Units.gridUnit * (root.tout || root.recherche !== "" ? 1.7 : 2.3)
                        highlighted: ListView.isCurrentItem && root.recherche !== ""
                        onClicked: root.lancerAppli(modelData.id)
                        contentItem: RowLayout {
                            spacing: Kirigami.Units.smallSpacing * 2
                            Kirigami.Icon {
                                source: modelData.icone
                                Layout.preferredWidth: root.tout || root.recherche !== "" ? Kirigami.Units.iconSizes.small : Kirigami.Units.iconSizes.medium
                                Layout.preferredHeight: Layout.preferredWidth
                            }
                            QQC2.Label { text: modelData.nom; Layout.fillWidth: true; elide: Text.ElideRight }
                        }
                    }
                    QQC2.Label {
                        anchors.centerIn: parent
                        visible: vue.count === 0 && root.applis.length > 0
                        text: "Aucun résultat"
                        opacity: 0.6
                    }
                }
                Kirigami.Separator { Layout.fillWidth: true }
                QQC2.ItemDelegate {
                    Layout.fillWidth: true
                    visible: root.recherche === ""
                    text: root.tout ? "◂  Précédent" : "Tous les programmes  ▸"
                    font.bold: true
                    onClicked: root.tout = !root.tout
                }
                QQC2.TextField {
                    id: champ
                    Layout.fillWidth: true
                    placeholderText: "Rechercher les programmes et fichiers"
                    focus: true
                    onTextChanged: { root.recherche = text; vue.currentIndex = 0 }
                    Keys.onReturnPressed: if (vue.count > 0) root.lancerAppli(vue.model[Math.max(0, vue.currentIndex)].id)
                    Keys.onDownPressed: vue.incrementCurrentIndex()
                    Keys.onUpPressed: vue.decrementCurrentIndex()
                    Connections {
                        target: root
                        function onExpandedChanged() { if (root.expanded) { champ.text = ""; champ.forceActiveFocus() } }
                    }
                }
            }
        }

        // --- Colonne de droite : compte, dossiers, système (fond un peu plus sombre, comme Windows 7) ---
        Rectangle {
            Layout.fillHeight: true
            Layout.fillWidth: true
            Layout.leftMargin: Kirigami.Units.smallSpacing
            radius: 4
            color: Qt.rgba(Kirigami.Theme.textColor.r, Kirigami.Theme.textColor.g, Kirigami.Theme.textColor.b, 0.06)
        ColumnLayout {
            anchors.fill: parent
            anchors.margins: Kirigami.Units.smallSpacing * 2
            spacing: 0
            Kirigami.Icon {
                Layout.alignment: Qt.AlignHCenter
                Layout.preferredWidth: Kirigami.Units.gridUnit * 3.2
                Layout.preferredHeight: Layout.preferredWidth
                Layout.bottomMargin: Kirigami.Units.smallSpacing
                source: root.avatar !== "" ? "file://" + root.avatar : "user-identity"
            }
            component Lien: QQC2.ItemDelegate {
                property string cible
                property string commande: ""
                Layout.fillWidth: true
                implicitHeight: Kirigami.Units.gridUnit * 1.8
                onClicked: commande !== "" ? root.lancer(commande) : root.ouvrir(cible)
            }
            Lien { text: root.utilisateur; cible: root.maison; font.bold: true }
            Lien { text: "Documents"; cible: root.dossiers.documents || root.maison }
            Lien { text: "Images"; cible: root.dossiers.images || root.maison }
            Lien { text: "Musique"; cible: root.dossiers.musique || root.maison }
            Lien { text: "Téléchargements"; cible: root.dossiers.telechargements || root.maison }
            Kirigami.Separator { Layout.fillWidth: true; Layout.topMargin: 4; Layout.bottomMargin: 4 }
            Lien { text: "Ordinateur"; commande: "dolphin /" }
            Lien { text: "Paramètres"; commande: "nounoursos-parametres" }
            Lien { text: "Magasin"; commande: "nounoursos-magasin" }
            Lien { text: "Centre de jeux"; commande: "nounoursos-jeux" }
            Lien { text: "Aide et support"; commande: "xdg-open https://nounourscorp.fr/nounoursos/" }
            Item { Layout.fillHeight: true }
            RowLayout {
                Layout.alignment: Qt.AlignRight
                spacing: 0
                QQC2.Button {
                    text: "Arrêter"
                    onClicked: root.lancer(root.session + "promptShutDown")
                }
                QQC2.Button {
                    id: plus
                    text: "▸"
                    implicitWidth: Kirigami.Units.gridUnit * 1.6
                    onClicked: menuArret.popup(plus, plus.width, 0)
                    QQC2.Menu {
                        id: menuArret
                        QQC2.MenuItem { text: "Changer d'utilisateur"; onTriggered: root.lancer("qdbus6 org.kde.ksmserver /KSMServer openSwitchUserDialog") }
                        QQC2.MenuItem { text: "Fermer la session"; onTriggered: root.lancer(root.session + "promptLogout") }
                        QQC2.MenuItem { text: "Verrouiller"; onTriggered: root.lancer("loginctl lock-session") }
                        QQC2.MenuSeparator { }
                        QQC2.MenuItem { text: "Redémarrer"; onTriggered: root.lancer(root.session + "promptReboot") }
                        QQC2.MenuItem { text: "Mettre en veille"; onTriggered: root.lancer("systemctl suspend") }
                    }
                }
            }
        }
        }
    }
}
