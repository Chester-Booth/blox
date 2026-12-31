import qs.shared
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Quickshell
import "CalendarDetailHelpers.js" as DetailHelpers

// Floating detail view for a selected calendar event.
FloatingWindow {
    id: details

    required property var controller
    required property var targetScreen
    required property var hostOwner
    readonly property var attachments: details.controller.activeEvent && details.controller.activeEvent.attachments ? details.controller.activeEvent.attachments : []
    readonly property string descriptionHtml: DetailHelpers.formatDescriptionHtml(details.controller.activeEvent ? details.controller.activeEvent.description : "")
    readonly property int descriptionHeight: detailsDescriptionScroll.visible ? Math.min(120, Math.ceil(detailsDescription.contentHeight) + 4) : 0
    readonly property int attachmentsHeight: detailsAttachments.visible ? Math.min(104, details.attachments.length * 34) + 6 : 0

    screen: targetScreen
    visible: controller.detailsOpen
    title: "Blox Calendar Event Details"
    implicitWidth: 320
    implicitHeight: Math.min(
        460,
        156 + (detailsLocation.visible ? 24 : 0) + (detailsRecurrence.visible ? 24 : 0) + descriptionHeight + attachmentsHeight
    )
    minimumSize: Qt.size(280, scopeOverlay.visible ? scopeOverlay.contentHeight + Theme.scaledSpacing(24) : 156)
    color: "transparent"
    onClosed: controller.closeChildren()
    onVisibleChanged: {
        if (visible)
            hostOwner.floatWindow("Blox Calendar Event Details", 320, implicitHeight);
    }

    Shortcut {
        sequence: "Escape"
        onActivated: details.controller.confirmDeleteOpen ? details.controller.cancelDelete() : details.controller.closeChildren()
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: Theme.scaledSpacing(1)
        radius: Theme.scaledRadius(12)
        color: Theme.surface
        border.color: Theme.border
        clip: true
        opacity: details.controller.childPositionReady ? 1 : 0

        ColumnLayout {
            enabled: !details.controller.confirmDeleteOpen
            anchors.fill: parent
            anchors.margins: Theme.scaledSpacing(14)
            spacing: Theme.scaledSpacing(10)

            RowLayout {
                Layout.fillWidth: true
                Layout.minimumHeight: 34
                Layout.preferredHeight: 34
                Layout.maximumHeight: 34

                Item {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 34

                    Text {
                        anchors.fill: parent
                        text: details.controller.activeEvent ? details.controller.activeEvent.title : "Event details"
                        color: Theme.foreground
                        font.family: Theme.bodyFontFamily
                        font.pixelSize: 18
                        font.bold: true
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }

                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.SizeAllCursor
                        onPressed: details.contentItem.QsWindow.window.startSystemMove()
                    }
                }

                Item {
                    Layout.preferredWidth: 64
                    Layout.maximumWidth: 64
                    Layout.preferredHeight: 34
                    Layout.maximumHeight: 34
                    HoverHandler { id: detailsEditHover }
                    BloxToolTip {
                        objectName: "calendar-details-edit-reason"
                        shown: detailsEditHover.hovered && !detailsEditButton.enabled
                            && details.hostOwner.eventEditDisabledReason(details.controller.activeEvent).length > 0
                        text: details.hostOwner.eventEditDisabledReason(details.controller.activeEvent)
                    }
                    BloxButton {
                        id: detailsEditButton
                        objectName: "calendar-details-edit"
                        anchors.fill: parent
                        text: "Edit"
                        iconName: "pencil-simple"
                        accent: Theme.accent
                        enabled: !!details.controller.activeEvent && details.controller.activeEvent.can_edit && !details.controller.activeEvent.busy
                        onClicked: details.controller.editEvent(details.controller.activeEvent)
                    }
                }

                BloxButton {
                    compact: true
                    iconName: "x"
                    onClicked: details.controller.closeChildren()
                }
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.minimumHeight: 1
                Layout.preferredHeight: 1
                Layout.maximumHeight: 1
                color: Theme.border
            }

            RowLayout {
                Layout.fillWidth: true

                PhosphorIcon {
                    Layout.preferredWidth: 17; Layout.preferredHeight: 17
                    Layout.maximumWidth: 17; Layout.maximumHeight: 17
                    iconName: "calendar-blank"
                    iconColor: Theme.accent
                }

                Text {
                    Layout.fillWidth: true
                    text: details.controller.activeEvent
                        ? (details.controller.activeEvent.time.kind === "all_day"
                            ? details.controller.activeEvent.time.start_date
                            : Qt.formatDateTime(details.hostOwner.startDate(), "dddd d MMMM · h:mm ap") + "–" + Qt.formatTime(details.hostOwner.endDate(), "h:mm ap"))
                        : ""
                    color: Theme.accent
                    font.family: Theme.bodyFontFamily
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
            }

            RowLayout {
                id: detailsLocation
                Layout.fillWidth: true
                visible: !!(details.controller.activeEvent && details.controller.activeEvent.location)

                PhosphorIcon {
                    Layout.preferredWidth: 17; Layout.preferredHeight: 17
                    Layout.maximumWidth: 17; Layout.maximumHeight: 17
                    iconName: "map-pin"
                    iconColor: Theme.muted
                }

                Text {
                    Layout.fillWidth: true
                    text: details.controller.activeEvent ? details.controller.activeEvent.location : ""
                    color: Theme.foreground
                    font.family: Theme.bodyFontFamily
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                }
            }

            RowLayout {
                id: detailsRecurrence
                Layout.fillWidth: true
                visible: !!(details.controller.activeEvent && details.controller.activeEvent.recurrence && details.controller.activeEvent.recurrence.summary)

                PhosphorIcon {
                    Layout.preferredWidth: 17; Layout.preferredHeight: 17
                    Layout.maximumWidth: 17; Layout.maximumHeight: 17
                    iconName: "arrows-clockwise"
                    iconColor: Theme.muted
                }

                Text {
                    Layout.fillWidth: true
                    text: details.controller.activeEvent && details.controller.activeEvent.recurrence ? details.controller.activeEvent.recurrence.summary : ""
                    color: Theme.muted
                    font.family: Theme.bodyFontFamily
                    font.pixelSize: 12
                }
            }

            ScrollView {
                id: detailsDescriptionScroll
                Layout.fillWidth: true
                Layout.fillHeight: true
                visible: details.descriptionHtml.length > 0
                contentWidth: availableWidth
                clip: true

                Text {
                    id: detailsDescription
                    objectName: "calendar-details-description"
                    width: detailsDescriptionScroll.availableWidth
                    text: details.descriptionHtml
                    textFormat: Text.StyledText
                    color: Theme.muted
                    linkColor: Theme.accent
                    font.family: Theme.bodyFontFamily
                    font.pixelSize: 12
                    wrapMode: Text.Wrap
                    onLinkActivated: function(url) {
                        details.hostOwner.openExternalUrl(url);
                    }

                    HoverHandler {
                        cursorShape: detailsDescription.hoveredLink ? Qt.PointingHandCursor : Qt.ArrowCursor
                    }
                }
            }

            ScrollView {
                id: detailsAttachments
                objectName: "calendar-details-attachments"
                Layout.fillWidth: true
                Layout.preferredHeight: Math.min(104, attachmentsColumn.implicitHeight)
                Layout.maximumHeight: 104
                visible: details.attachments.length > 0
                contentWidth: availableWidth
                clip: true

                ColumnLayout {
                    id: attachmentsColumn
                    width: detailsAttachments.availableWidth
                    spacing: Theme.scaledSpacing(4)

                    Repeater {
                        id: attachmentsRepeater
                        objectName: "calendar-details-attachments-repeater"
                        model: details.attachments

                        Rectangle {
                            id: attachmentRow
                            objectName: "calendar-details-attachment-" + index
                            required property var modelData
                            required property int index

                            Layout.fillWidth: true
                            implicitHeight: 30
                            radius: Theme.scaledRadius(8)
                            color: attachmentTap.pressed
                                ? Theme.withAlpha(Theme.accent, 0.2)
                                : attachmentHover.hovered
                                    ? Theme.surfaceAlt
                                    : Theme.withAlpha(Theme.surfaceAlt, 0.55)
                            border.color: attachmentHover.hovered ? Theme.accent : Theme.border
                            border.width: 1

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: Theme.scaledSpacing(8)
                                anchors.rightMargin: Theme.scaledSpacing(8)
                                spacing: Theme.scaledSpacing(6)

                                PhosphorIcon {
                                    Layout.preferredWidth: 15
                                    Layout.preferredHeight: 15
                                    Layout.maximumWidth: 15
                                    Layout.maximumHeight: 15
                                    iconName: DetailHelpers.attachmentIconName(attachmentRow.modelData.mime_type, attachmentRow.modelData.title)
                                    iconColor: Theme.accent
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: attachmentRow.modelData.title
                                    color: Theme.foreground
                                    font.family: Theme.bodyFontFamily
                                    font.pixelSize: 12
                                    elide: Text.ElideRight
                                }

                                PhosphorIcon {
                                    Layout.preferredWidth: 13
                                    Layout.preferredHeight: 13
                                    Layout.maximumWidth: 13
                                    Layout.maximumHeight: 13
                                    iconName: "arrow-square-out"
                                    iconColor: attachmentHover.hovered ? Theme.accent : Theme.muted
                                }
                            }

                            HoverHandler {
                                id: attachmentHover
                                cursorShape: Qt.PointingHandCursor
                            }

                            TapHandler {
                                id: attachmentTap
                                onTapped: details.hostOwner.openExternalUrl(attachmentRow.modelData.file_url)
                            }
                        }
                    }
                }
            }

            Item {
                Layout.fillHeight: true
                visible: !detailsDescriptionScroll.visible
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.minimumHeight: implicitHeight
                Layout.preferredHeight: implicitHeight
                Layout.maximumHeight: implicitHeight

                Rectangle {
                    width: 8; height: 8; radius: Theme.scaledRadius(4)
                    color: details.controller.activeEvent && details.controller.activeEvent.colour ? details.controller.activeEvent.colour.display : Theme.accent
                }

                Text {
                    Layout.fillWidth: true
                    text: details.controller.activeEvent && details.controller.activeEvent.calendar ? details.controller.activeEvent.calendar.summary : ""
                    color: Theme.muted
                    font.family: Theme.bodyFontFamily
                    font.pixelSize: 11
                }
            }
        }

        CalendarDeleteConfirmOverlay {
            id: scopeOverlay
            anchors.fill: parent
            visible: details.controller.confirmDeleteOpen && !details.controller.deleteStandalone
            controller: details.controller
            embedded: true
        }

        WindowResizeHandles { targetWindow: details; baseZ: 90 }
    }
}
