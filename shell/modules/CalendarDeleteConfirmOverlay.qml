import qs.shared
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// Shared by the editor, event details and standalone agenda actions.
Rectangle {
    id: confirmation

    required property var controller
    property bool embedded: true
    readonly property bool recurring: !!(controller && controller.deleteEvent && controller.deleteEvent.recurrence && controller.deleteEvent.recurrence.master_id)

    readonly property bool editing: !!controller.pendingEdit
    readonly property int contentHeight: column.implicitHeight + 2 * Theme.scaledSpacing(14)
    readonly property var event: controller.deleteEvent

    MouseArea { anchors.fill: parent }

    color: embedded ? Theme.withAlpha(Theme.background, 0.86) : Theme.surface
    radius: embedded ? 0 : Theme.scaledRadius(12)
    border.color: embedded ? "transparent" : Theme.border
    z: 100

    Rectangle {
        anchors.centerIn: parent
        width: confirmation.embedded ? parent.width - 2 * Theme.scaledSpacing(14) : parent.width
        height: confirmation.embedded ? confirmation.contentHeight : parent.height
        radius: confirmation.embedded ? Theme.scaledRadius(10) : confirmation.radius
        color: confirmation.embedded ? Theme.surface : "transparent"
        border.color: confirmation.embedded ? Theme.border : "transparent"

        ColumnLayout {
            id: column
            anchors.fill: parent
            anchors.margins: Theme.scaledSpacing(14)
            spacing: Theme.scaledSpacing(9)

            Text {
                Layout.fillWidth: true
                text: confirmation.recurring ? (confirmation.editing ? "Edit recurring event" : "Delete recurring event") : "Delete \"" + (confirmation.controller.deleteEvent ? confirmation.controller.deleteEvent.title : "event") + "\"?"
                color: Theme.foreground
                font.family: Theme.bodyFontFamily
                font.pixelSize: 14
                font.bold: true
                wrapMode: Text.Wrap
            }

            CalendarNotice {
                Layout.fillWidth: true
                visible: !confirmation.editing && !!confirmation.controller.deleteNotice
                notice: confirmation.controller.deleteNotice
                actionText: confirmation.controller.deleteNotice && confirmation.controller.deleteNotice.retryable ? "Retry" : ""
                onActionTriggered: confirmation.controller.retrySurfaceNotice("delete")
            }

            Text {
                Layout.fillWidth: true
                text: {
                    const ev = confirmation.event;
                    if (!confirmation.recurring || !ev)
                        return "This cannot be undone here.";
                    const when = ev.time.kind === "all_day" ? ev.time.start_date : Qt.formatDateTime(new Date(ev.time.start_ms), "ddd d MMM, HH:mm");
                    return ev.title + " · " + when;
                }
                elide: Text.ElideRight
                textFormat: Text.PlainText
                color: Theme.muted
                font.family: Theme.bodyFontFamily
                font.pixelSize: 11
            }

            Repeater {
                model: !confirmation.recurring ? 0 : confirmation.editing ? 2 : 3

                RadioButton {
                    id: option
                    required property int index
                    readonly property string scope: ["instance", "following", "series"][index]
                    Layout.fillWidth: true
                    Layout.preferredHeight: Math.max(22, Theme.scaledSpacing(26))
                    text: ["This event", "This and following events", "All events"][index]
                    checked: confirmation.controller.deleteScope === scope
                    enabled: !confirmation.controller.deleteSaving
                    onClicked: confirmation.controller.deleteScope = scope
                    padding: Theme.scaledSpacing(1)
                    spacing: Theme.scaledSpacing(10)
                    background: Rectangle {
                        color: option.hovered || option.visualFocus ? Theme.surfaceAlt : "transparent"
                        radius: Theme.scaledRadius(6)
                    }
                    indicator: Rectangle {
                        width: 16
                        height: width
                        anchors.verticalCenter: parent.verticalCenter
                        radius: width / 2
                        color: "transparent"
                        border.width: 2
                        border.color: option.checked ? Theme.blue : Theme.muted
                        Rectangle {
                            anchors.centerIn: parent
                            width: 8
                            height: width
                            radius: width / 2
                            color: Theme.blue
                            visible: option.checked
                        }
                    }
                    contentItem: Text {
                        leftPadding: option.indicator.width + option.spacing
                        text: option.text
                        color: Theme.foreground
                        font.family: Theme.bodyFontFamily
                        font.pixelSize: 13
                        verticalAlignment: Text.AlignVCenter
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true

                Item { Layout.fillWidth: true }

                BloxButton {
                    text: "Cancel"
                    enabled: !confirmation.controller.deleteSaving
                    onClicked: confirmation.controller.cancelDelete()
                }

                BloxButton {
                    text: confirmation.editing ? "Save" : confirmation.controller.deleteSaving ? "Deleting…" : "Delete"
                    enabled: !confirmation.controller.deleteSaving
                        && !(confirmation.controller.deleteNotice && confirmation.controller.deleteNotice.code === "reconciliation_failed")
                    destructive: !confirmation.editing
                    onClicked: confirmation.controller.confirmDelete()
                }
            }
        }
    }
}
