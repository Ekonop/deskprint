import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.ApplicationWindow {
    id: root
    title: "Deskprint"
    width: 880
    height: 640
    minimumWidth: 640
    minimumHeight: 480

    // Closing hides to tray instead of quitting.
    onClosing: (close) => { close.accepted = false; root.hide() }

    pageStack.initialPage: Kirigami.Page {
        title: "Desktop snapshots"
        padding: Kirigami.Units.largeSpacing

        actions: [
            Kirigami.Action {
                text: "Refresh"
                icon.name: "view-refresh"
                onTriggered: backend.refresh()
            }
        ]

        ColumnLayout {
            anchors.fill: parent
            spacing: Kirigami.Units.largeSpacing

            // ---- status card ----
            Kirigami.Card {
                Layout.fillWidth: true
                header: Kirigami.Heading { text: "This machine"; level: 3 }
                contentItem: ColumnLayout {
                    Controls.Label {
                        text: backend.status
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                    Controls.Label {
                        text: backend.drift
                        visible: backend.drift.length > 0
                        opacity: 0.8
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                    Controls.Label {
                        text: backend.remote
                        opacity: 0.8
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }
            }

            // ---- actions ----
            RowLayout {
                Layout.fillWidth: true
                spacing: Kirigami.Units.smallSpacing

                Controls.Button {
                    text: backend.busy ? "Working…" : "Capture now"
                    icon.name: "camera-photo"
                    highlighted: true
                    enabled: !backend.busy
                    onClicked: backend.capture(pushCheck.checked)
                }
                Controls.CheckBox {
                    id: pushCheck
                    text: "push to remote"
                    checked: true
                }
                Controls.Button {
                    text: "What changed?"
                    icon.name: "document-compare"
                    enabled: !backend.busy
                    onClicked: backend.showDiff()
                }
                Controls.Button {
                    text: "Restore plan"
                    icon.name: "document-preview"
                    enabled: !backend.busy
                    onClicked: backend.restorePlan()
                }
                Item { Layout.fillWidth: true }
                Controls.Label { text: "Auto-snapshot 6h" }
                Controls.Switch {
                    checked: backend.scheduleEnabled
                    onToggled: backend.toggleSchedule(checked)
                }
            }

            // ---- timeline + detail ----
            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: Kirigami.Units.largeSpacing

                ColumnLayout {
                    Layout.preferredWidth: 340
                    Layout.fillHeight: true
                    Kirigami.Heading { text: "Timeline"; level: 4 }
                    ListView {
                        id: timelineView
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        model: backend.timeline
                        delegate: Controls.ItemDelegate {
                            width: timelineView.width
                            highlighted: ListView.isCurrentItem
                            contentItem: ColumnLayout {
                                spacing: 0
                                Controls.Label {
                                    text: modelData.date
                                    font.bold: true
                                }
                                Controls.Label {
                                    text: modelData.title + "  ·  " + modelData.hash
                                    opacity: 0.7
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }
                            }
                            onClicked: {
                                timelineView.currentIndex = index
                                backend.selectSnapshot(index)
                            }
                        }
                        Controls.Label {
                            anchors.centerIn: parent
                            visible: timelineView.count === 0
                            text: "No snapshots yet"
                            opacity: 0.6
                        }
                    }
                }

                Kirigami.Separator { Layout.fillHeight: true }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    Kirigami.Heading { text: "Snapshot"; level: 4 }
                    Controls.Label {
                        text: backend.detail
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                    RowLayout {
                        Controls.CheckBox {
                            id: restorePkgs
                            text: "packages"
                            checked: true
                        }
                        Controls.CheckBox {
                            id: restoreCfgs
                            text: "config + services"
                            checked: true
                        }
                        Controls.Button {
                            text: "Restore…"
                            icon.name: "edit-undo"
                            enabled: !backend.busy
                            onClicked: confirmDialog.open()
                        }
                    }
                    Kirigami.Heading { text: "Log"; level: 4 }
                    Controls.ScrollView {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Controls.TextArea {
                            text: backend.log
                            readOnly: true
                            wrapMode: TextEdit.Wrap
                            font.family: "monospace"
                            font.pixelSize: 12
                        }
                    }
                }
            }
        }
    }

    Kirigami.PromptDialog {
        id: confirmDialog
        title: "Restore this desktop?"
        subtitle: "Packages install in a terminal (sudo prompt there). " +
                  "Config files are backed up before being overwritten. " +
                  "/etc is never auto-applied."
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        onAccepted: backend.restoreApply(restorePkgs.checked, restoreCfgs.checked)
    }
}
