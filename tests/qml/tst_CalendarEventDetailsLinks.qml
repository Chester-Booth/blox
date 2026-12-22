import QtQuick
import QtQuick.Window
import QtTest
import "../../shell/modules" as Modules
import "../../shell/modules/CalendarDetailHelpers.js" as DetailHelpers

TestCase {
    id: testCase
    name: "CalendarEventDetailsLinks"
    when: windowShown

    property var hostWindow: null

    Component {
        id: detailHostComponent

        Window {
            id: host

            width: 360
            height: 480
            visible: true

            property var opened: []

            QtObject {
                id: controllerFixture

                property bool detailsOpen: true
                property bool confirmDeleteOpen: false
                property bool deleteStandalone: false
                property bool childPositionReady: true
                property var activeEvent: ({
                    title: "Exam: Resilient Distributed Systems",
                    location: "The Edge (Sports Hall 2)",
                    description: "Seat: 15\nTimetable: https://drive.google.com/file/d/abc123/view",
                    can_edit: true,
                    busy: false,
                    capability_reason: "",
                    time: {
                        kind: "timed",
                        start_ms: Date.parse("2027-01-12T14:00:00Z"),
                        end_ms: Date.parse("2027-01-12T16:00:00Z")
                    },
                    colour: { display: "#e67c73" },
                    calendar: { summary: "main" },
                    recurrence: { summary: "" },
                    attachments: [
                        {
                            title: "January 2027 Exam Timetable.png",
                            file_url: "https://drive.google.com/file/d/abc123/view",
                            mime_type: "image/png",
                            file_id: "abc123"
                        }
                    ]
                })

                function closeChildren() { detailsOpen = false; }
                function editEvent() {}
            }

            QtObject {
                id: ownerFixture

                function eventEditDisabledReason() { return ""; }
                function floatWindow() {}
                function startDate() { return new Date("2027-01-12T14:00:00Z"); }
                function endDate() { return new Date("2027-01-12T16:00:00Z"); }
                function openExternalUrl(url) {
                    host.opened = host.opened.concat([url]);
                    return true;
                }
            }

            Modules.CalendarEventDetailWindow {
                objectName: "calendar-details-window"
                width: implicitWidth
                height: implicitHeight
                controller: controllerFixture
                targetScreen: null
                hostOwner: ownerFixture
            }
        }
    }

    function cleanup() {
        if (hostWindow) {
            hostWindow.close();
            hostWindow.destroy();
            hostWindow = null;
        }
    }

    function test_format_description_linkifies_plain_urls_and_trims_punctuation() {
        const html = DetailHelpers.formatDescriptionHtml(
            "Room & seat <15>: https://drive.google.com/file/d/abc/view."
        );
        compare(
            html,
            "Room &amp; seat &lt;15&gt;: <a href=\"https://drive.google.com/file/d/abc/view\">https://drive.google.com/file/d/abc/view</a>."
        );
    }

    function test_format_description_normalises_google_html_and_rejects_unsafe_links() {
        const html = DetailHelpers.formatDescriptionHtml(
            "<p>See <a href=\"https://example.com/a?x=1&amp;y=2\" target=\"_blank\">exam guide</a><br><a href=\"javascript:alert(1)\">bad</a></p>"
        );
        compare(
            html,
            "See <a href=\"https://example.com/a?x=1&amp;y=2\">exam guide</a><br/>bad"
        );
    }

    function test_attachment_icon_names_match_bundled_phosphor_icons() {
        compare(DetailHelpers.attachmentIconName("image/png", "timetable.png"), "file-png");
        compare(DetailHelpers.attachmentIconName("application/pdf", "paper.pdf"), "file-pdf");
        compare(DetailHelpers.attachmentIconName("application/vnd.google-apps.spreadsheet", "grades"), "file-xls");
        compare(DetailHelpers.attachmentIconName("", "unknown.bin"), "file");
    }

    function test_detail_window_opens_description_links_and_attachments() {
        hostWindow = detailHostComponent.createObject(testCase);
        verify(hostWindow);
        tryCompare(hostWindow, "visible", true);

        const description = findChild(hostWindow, "calendar-details-description");
        verify(description);
        compare(description.textFormat, Text.StyledText);
        verify(description.text.indexOf("<a href=\"https://drive.google.com/file/d/abc123/view\">") >= 0);

        description.linkActivated("https://drive.google.com/file/d/abc123/view");
        compare(hostWindow.opened.length, 1);
        compare(hostWindow.opened[0], "https://drive.google.com/file/d/abc123/view");

        const repeater = findChild(hostWindow, "calendar-details-attachments-repeater");
        verify(repeater);
        tryCompare(repeater, "count", 1);
        const attachment = repeater.itemAt(0);
        verify(attachment);
        tryVerify(() => attachment.visible && attachment.width > 0 && attachment.height > 0);
        mouseClick(attachment, attachment.width / 2, attachment.height / 2);
        compare(hostWindow.opened.length, 2);
        compare(hostWindow.opened[1], "https://drive.google.com/file/d/abc123/view");
    }
}
