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
*/

import QtQuick
import QtQuick.Layouts

import org.kde.plasma.components as PlasmaComponents3
import org.kde.kirigami as Kirigami
import org.kde.kquickcontrolsaddons as KQuickControlsAddons

import org.kde.notificationmanager as NotificationManager

import "../components" as Components


BaseDelegate {
    id: delegateRoot

    Layout.preferredWidth: footerLoader.item?.implicitWidth ?? -1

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

        Rectangle {
            anchors.fill: parent
            radius: Math.round(width * 0.28)
            color: Qt.rgba(delegateRoot.__accent.r, delegateRoot.__accent.g, delegateRoot.__accent.b, 0.16)
            visible: !(icon.visible && tuile.image)
        }
        Kirigami.Icon {
            anchors.centerIn: parent
            width: Math.round(parent.width * 0.62)
            height: width
            source: delegateRoot.modelInterface.applicationIconSource || "preferences-desktop-notification-bell"
            visible: !icon.visible
        }
        Components.Icon {
            id: icon
            anchors.centerIn: parent
            width: tuile.image ? parent.width : Math.round(parent.width * 0.62)
            height: width
            modelInterface: delegateRoot.modelInterface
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
            font: Kirigami.Theme.smallFont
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
        Layout.maximumHeight: Kirigami.Units.gridUnit * modelInterface.maximumLineCount
        implicitWidth: -1
        implicitHeight: scroll.implicitHeight
        visible: delegateRoot.hasBodyText
        onClicked: {
            if (modelInterface.hasDefaultAction) {
                modelInterface.defaultActionInvoked();
            }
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

    // Temps restant : fine ligne arrondie sous la bulle (pleine pour une notification importante)
    Item {
        Layout.row: 4
        Layout.column: 0
        Layout.columnSpan: 2
        Layout.fillWidth: true
        Layout.topMargin: Kirigami.Units.largeSpacing
        implicitHeight: 3
        visible: delegateRoot.modelInterface.timeout > 0 || delegateRoot.__critique

        Rectangle {
            anchors.fill: parent
            radius: height / 2
            color: delegateRoot.__accent
            opacity: 0.15
        }
        Rectangle {
            readonly property real fraction: delegateRoot.__critique || delegateRoot.modelInterface.timeout <= 0 ? 1
                : delegateRoot.modelInterface.remainingTime / delegateRoot.modelInterface.timeout
            height: parent.height
            width: Math.max(height, Math.round(parent.width * fraction))
            radius: height / 2
            color: delegateRoot.__accent
            opacity: 0.85
        }
    }
}
