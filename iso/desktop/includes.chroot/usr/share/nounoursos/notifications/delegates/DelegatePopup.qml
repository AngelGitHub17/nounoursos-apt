/*
    Bulle de notification NounoursOS (remplace celle de Plasma 6.3, même fonctionnement).
    D'après DelegatePopup.qml de plasma-workspace :
    SPDX-FileCopyrightText: 2018-2019 Kai Uwe Broulik <kde@privat.broulik.de>
    SPDX-FileCopyrightText: 2024 Marco Martin <mart@kde.org>
    SPDX-FileCopyrightText: 2026 NounoursCorp

    SPDX-License-Identifier: GPL-2.0-only OR GPL-3.0-only OR LicenseRef-KDE-Accepted-GPL

    Mise en page : une tuile arrondie à gauche (image de la notification, sinon icône de l'application
    sur un fond teinté de la couleur d'accent), à droite le nom de l'application et l'heure en petit,
    le titre en gras, le texte, puis les boutons. Pas de bandeau d'en-tête ; le temps restant est
    une fine ligne arrondie en bas.

    La hauteur de la bulle ne doit JAMAIS dépendre du survol : Plasma met `timeout` à 0 tant que la
    souris est dessus. Si la ligne du temps restant disparaissait, la bulle rétrécissait, la souris en
    sortait, la ligne revenait… et la fenêtre était redimensionnée en boucle (plasmashell figé).
*/

import QtQuick
import QtQuick.Layouts
import QtQuick.Effects
import QtQuick.Window

import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kquickcontrolsaddons as KQuickControlsAddons

import org.kde.notificationmanager as NotificationManager

import "../components" as Components


BaseDelegate {
    id: delegateRoot

    // Le pied (boutons, progression) n'occupe que la colonne de droite : la tuile s'ajoute à sa largeur,
    // sinon les boutons dépassent du bord droit de la bulle
    Layout.preferredWidth: footerLoader.item ? footerLoader.item.implicitWidth + tuile.implicitWidth + columnSpacing : -1

    body: bodyLabel
    icon: icon
    footer: footerLoader.item
    columns: 2
    columnSpacing: Kirigami.Units.largeSpacing

    Accessible.role: Accessible.Notification

    readonly property bool __critique: modelInterface.urgency === NotificationManager.Notifications.CriticalUrgency
    readonly property color __accent: Kirigami.Theme.highlightColor

    // Tuile : image de la notification, sinon icône de l'application
    Item {
        id: tuile
        Layout.row: 0
        Layout.column: 0
        Layout.rowSpan: 4
        Layout.alignment: Qt.AlignTop
        Layout.topMargin: Kirigami.Units.smallSpacing
        implicitWidth: Kirigami.Units.iconSizes.large
        implicitHeight: Kirigami.Units.iconSizes.large

        // Une icône du thème (un nom) se pose sur la tuile ; une vraie image (photo, pochette) la remplit
        readonly property bool image: {
            const s = String(delegateRoot.modelInterface.icon || "");
            return s.startsWith("/") || s.startsWith("file:") || s.startsWith("image:") || s.startsWith("data:")
                || (!!delegateRoot.modelInterface.icon && typeof delegateRoot.modelInterface.icon !== "string");
        }

        readonly property int rayon: Math.round(width * 0.28)
        readonly property string chemin: {
            const s = typeof delegateRoot.modelInterface.icon === "string" ? delegateRoot.modelInterface.icon : "";
            return s.startsWith("/") ? "file://" + s : (s.startsWith("file:") ? s : "");
        }

        // Fond teinté, toujours là : une image qui n'est pas carrée garde la forme de la tuile
        Rectangle {
            anchors.fill: parent
            radius: tuile.rayon
            color: Qt.rgba(delegateRoot.__accent.r, delegateRoot.__accent.g, delegateRoot.__accent.b, 0.16)
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.round(parent.width * 0.62)
            height: width
            source: delegateRoot.modelInterface.applicationIconSource || "preferences-desktop-notification-bell"
            visible: !icon.visible
        }
        // Une vraie image remplit la tuile (recadrée, jamais déformée) et en prend les coins arrondis
        Item {
            id: contenu
            anchors.fill: parent
            // Le masque est un shader : en rendu logiciel (VM sans accélération), l'image reste visible, coins carrés
            layer.enabled: tuile.image && icon.visible && GraphicsInfo.api !== GraphicsInfo.Software
            layer.effect: MultiEffect {
                maskEnabled: true
                maskSource: masque
                maskThresholdMin: 0.5
                maskSpreadAtMin: 1.0
            }
            Components.Icon {
                id: icon
                anchors.centerIn: parent
                width: tuile.image ? parent.width : Math.round(parent.width * 0.62)
                height: width
                // Caché sous la photo recadrée, sans toucher à `visible` (Plasma s'en sert pour la mise en page)
                opacity: photo.visible ? 0 : 1
                modelInterface: delegateRoot.modelInterface
            }
            // Image donnée par un chemin : recadrée pour remplir la tuile, jamais déformée
            Image {
                id: photo
                anchors.fill: parent
                source: tuile.chemin
                fillMode: Image.PreserveAspectCrop
                sourceSize.width: width * Screen.devicePixelRatio
                sourceSize.height: height * Screen.devicePixelRatio
                asynchronous: true
                smooth: true
                visible: tuile.chemin !== "" && status === Image.Ready
            }
        }
        Rectangle {
            id: masque
            anchors.fill: parent
            radius: tuile.rayon
            visible: false
            layer.enabled: true
        }
    }

    // Nom de l'application · heure ................ boutons (réglages, réduire, fermer)
    RowLayout {
        id: entete
        Layout.row: 0
        Layout.column: 1
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing

        Rectangle {
            visible: delegateRoot.__critique
            implicitWidth: Kirigami.Units.smallSpacing * 2
            implicitHeight: implicitWidth
            radius: width / 2
            color: delegateRoot.__accent
        }
        PlasmaComponents3.Label {
            Layout.fillWidth: true
            text: delegateRoot.modelInterface.applicationName
                  + (delegateRoot.modelInterface.originName ? " · " + delegateRoot.modelInterface.originName : "")
            textFormat: Text.PlainText
            elide: Text.ElideRight
            // Plus petit que le titre quoi qu'il arrive (la « petite police » des réglages peut être agrandie)
            font.family: Kirigami.Theme.defaultFont.family
            font.pointSize: Kirigami.Theme.defaultFont.pointSize * 0.85
            opacity: 0.65
        }
        Components.HeadingButtons {
            id: boutons
            modelInterface: delegateRoot.modelInterface
            opacity: 0.8
        }
    }

    Components.Summary {
        id: summary
        Layout.row: 1
        Layout.column: 1
        Layout.fillWidth: true
        modelInterface: delegateRoot.modelInterface
        font.weight: Font.DemiBold

        KQuickControlsAddons.MouseEventListener {
            anchors.fill: parent
            visible: modelInterface.hasDefaultAction && !delegateRoot.hasBodyText
            onClicked: modelInterface.defaultActionInvoked();
        }
    }

    KQuickControlsAddons.MouseEventListener {
        Layout.row: 2
        Layout.column: 1
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.topMargin: summary.visible ? Math.round(Kirigami.Units.smallSpacing / 2) : 0
        // Un nombre entier de lignes : la dernière n'est jamais coupée à mi-hauteur
        Layout.maximumHeight: modelInterface.maximumLineCount > 0
            ? Math.ceil(mesureTexte.lineSpacing) * modelInterface.maximumLineCount : Number.POSITIVE_INFINITY
        implicitWidth: -1
        implicitHeight: scroll.implicitHeight
        visible: delegateRoot.hasBodyText
        onClicked: {
            if (modelInterface.hasDefaultAction) {
                modelInterface.defaultActionInvoked();
            }
        }
        FontMetrics {
            id: mesureTexte
            font: bodyLabel.font
        }
        PlasmaComponents3.ScrollView {
            id: scroll
            anchors.fill: parent
            contentWidth: bodyLabel.width
            PlasmaComponents3.ScrollBar.vertical.visible: modelInterface.maximumLineCount > 0 && bodyLabel.implicitHeight > parent.Layout.maximumHeight
            PlasmaComponents3.ScrollBar.horizontal.visible: false

            Components.Body {
                id: bodyLabel
                width: scroll.contentItem.width
                modelInterface: delegateRoot.modelInterface
                opacity: 0.85
                Accessible.ignored: true
            }
        }
    }

    Components.FooterLoader {
        id: footerLoader
        Layout.row: 3
        Layout.column: 1
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.smallSpacing
        modelInterface: delegateRoot.modelInterface
        iconContainerItem: icon
    }

    // Temps restant : fine ligne arrondie sous la bulle (pleine pour une notification importante).
    // Sa place est toujours réservée ; au survol (timeout = 0) elle reste où elle en était.
    Item {
        id: tempsRestant
        Layout.row: 4
        Layout.column: 0
        Layout.columnSpan: 2
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        implicitWidth: -1
        implicitHeight: 3

        // Dernière durée connue (jamais remise à 0 par le survol)
        property real duree: 0
        readonly property bool expire: duree > 0
        Component.onCompleted: duree = delegateRoot.modelInterface.timeout

        Connections {
            target: delegateRoot.modelInterface
            function onTimeoutChanged() {
                if (delegateRoot.modelInterface.timeout > 0) {
                    tempsRestant.duree = delegateRoot.modelInterface.timeout;
                }
            }
        }

        Rectangle {
            visible: tempsRestant.expire || delegateRoot.__critique
            readonly property real fraction: delegateRoot.__critique || !tempsRestant.expire ? 1
                : Math.max(0, Math.min(1, delegateRoot.modelInterface.remainingTime / tempsRestant.duree))
            height: parent.height
            width: Math.max(height, Math.round(parent.width * fraction))
            radius: height / 2
            color: delegateRoot.__accent
            opacity: 0.7
        }
    }
}
