import QtQuick
import QtQuick.Controls as Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

// Deskprint — Linear-dark, Apple-disciplined. Custom surfaces, no stock cards.
Controls.ApplicationWindow {
    id: root
    title: "Deskprint"
    visible: true
    width: 1100
    height: 720
    minimumWidth: 940
    minimumHeight: 580
    color: bg

    readonly property color bg: "#0c0e12"
    readonly property color panel: "#12151c"
    readonly property color card: "#161a23"
    readonly property color cardHover: "#1b202c"
    readonly property color stroke: "#232936"
    readonly property color ink: "#eef1f6"
    readonly property color inkDim: "#9aa4b5"
    readonly property color inkFaint: "#5d6779"
    readonly property color accent: backend.accent
    readonly property color accent2: backend.accent2
    readonly property color good: "#3ddc97"
    readonly property color warn: "#ffb454"

    onClosing: (close) => { close.accepted = false; root.hide() }

    component Chip: Rectangle {
        property string label
        property string value
        radius: 12
        color: root.card
        border.color: root.stroke
        implicitWidth: chipCol.implicitWidth + 28
        implicitHeight: 58
        Column {
            id: chipCol
            anchors.centerIn: parent
            spacing: 1
            Text {
                text: value; color: root.ink
                font.pixelSize: 19; font.weight: Font.DemiBold
                anchors.horizontalCenter: parent.horizontalCenter
            }
            Text {
                text: label; color: root.inkFaint; font.pixelSize: 11
                anchors.horizontalCenter: parent.horizontalCenter
            }
        }
    }

    component GhostButton: Controls.Button {
        id: btn
        font.pixelSize: 13
        padding: 9
        leftPadding: 14; rightPadding: 14
        contentItem: Text {
            text: btn.text; color: root.ink; font: btn.font
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        background: Rectangle {
            radius: 10
            color: btn.hovered ? root.cardHover : root.card
            border.color: root.stroke
            Behavior on color { ColorAnimation { duration: 120 } }
        }
    }


    StackLayout {
        anchors.fill: parent
        currentIndex: backend.needsSetup ? 0 : 1

        // ---------------- onboarding ----------------
        Item {
            Rectangle {
                anchors.centerIn: parent
                width: 580
                height: onbCol.implicitHeight + 56
                radius: 20
                color: root.panel
                border.color: root.stroke
                ColumnLayout {
                    id: onbCol
                    anchors.fill: parent
                    anchors.margins: 28
                    spacing: 16

                    RowLayout {
                        spacing: 14
                        Rectangle {
                            width: 52; height: 52; radius: 15
                            gradient: Gradient {
                                GradientStop { position: 0; color: root.accent }
                                GradientStop { position: 1; color: root.accent2 }
                            }
                            Kirigami.Icon {
                                anchors.centerIn: parent
                                width: 27; height: 27
                                source: "camera-photo"; color: "white"
                            }
                        }
                        ColumnLayout {
                            spacing: 2
                            Text { text: "Welcome to Deskprint"; color: root.ink
                                   font.pixelSize: 22; font.weight: Font.DemiBold }
                            Text { text: "Snapshot your desktop to git. Rebuild it anywhere."
                                   color: root.inkDim; font.pixelSize: 13 }
                        }
                    }

                    Text { text: "SNAPSHOT FOLDER"; color: root.inkFaint
                           font.pixelSize: 10; font.weight: Font.DemiBold
                           font.letterSpacing: 1.4 }
                    Controls.TextField {
                        id: onbRepo
                        text: backend.defaultRepo
                        color: root.ink; font.pixelSize: 13
                        Layout.fillWidth: true
                        background: Rectangle {
                            radius: 10; color: root.card
                            border.color: root.stroke
                        }
                    }

                    Text { text: "WHERE SHOULD SNAPSHOTS GO?"; color: root.inkFaint
                           font.pixelSize: 10; font.weight: Font.DemiBold
                           font.letterSpacing: 1.4 }
                    ColumnLayout {
                        spacing: 8
                        Controls.RadioButton {
                            id: modeCreate; checked: true
                            text: "Create a private GitHub repo for me"
                            font.pixelSize: 13
                            contentItem: Text {
                                text: modeCreate.text; color: root.ink
                                font: modeCreate.font
                                leftPadding: modeCreate.indicator.width + 9
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        Controls.TextField {
                            id: onbGithubName
                            visible: modeCreate.checked
                            text: "deskprint-snapshot"
                            placeholderText: "repo name"
                            color: root.ink; font.pixelSize: 13
                            Layout.fillWidth: true; Layout.leftMargin: 30
                            background: Rectangle {
                                radius: 10; color: root.card
                                border.color: root.stroke
                            }
                        }
                        Controls.RadioButton {
                            id: modeRemote
                            text: "I already have a repo"
                            font.pixelSize: 13
                            contentItem: Text {
                                text: modeRemote.text; color: root.ink
                                font: modeRemote.font
                                leftPadding: modeRemote.indicator.width + 9
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                        Controls.TextField {
                            id: onbRemote
                            visible: modeRemote.checked
                            placeholderText: "git@github.com:you/deskprint-snapshot.git"
                            color: root.ink; font.pixelSize: 13
                            Layout.fillWidth: true; Layout.leftMargin: 30
                            background: Rectangle {
                                radius: 10; color: root.card
                                border.color: root.stroke
                            }
                        }
                        Controls.RadioButton {
                            id: modeLocal
                            text: "Local only for now"
                            font.pixelSize: 13
                            contentItem: Text {
                                text: modeLocal.text; color: root.ink
                                font: modeLocal.font
                                leftPadding: modeLocal.indicator.width + 9
                                verticalAlignment: Text.AlignVCenter
                            }
                        }
                    }

                    RowLayout {
                        Layout.fillWidth: true
                        ColumnLayout {
                            spacing: 2
                            Layout.fillWidth: true
                            Text { text: "Auto-snapshot every 6 hours"
                                   color: root.ink; font.pixelSize: 13
                                   font.weight: Font.Medium }
                            Text { text: "A systemd timer captures and pushes quietly."
                                   color: root.inkFaint; font.pixelSize: 11 }
                        }
                        Controls.Switch { id: onbSchedule; checked: true }
                    }

                    Controls.Button {
                        id: onbFinish
                        text: backend.busy ? "Setting up…" : "Set up & take first snapshot"
                        enabled: !backend.busy
                        Layout.fillWidth: true
                        font.pixelSize: 14; font.weight: Font.DemiBold
                        padding: 13
                        contentItem: Text {
                            text: onbFinish.text; color: "white"
                            font: onbFinish.font
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        background: Rectangle {
                            radius: 12
                            opacity: onbFinish.enabled ? 1 : 0.55
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: root.accent }
                                GradientStop { position: 1; color: root.accent2 }
                            }
                        }
                        onClicked: backend.runSetup(
                            onbRepo.text,
                            modeCreate.checked ? "create"
                                : modeRemote.checked ? "remote" : "local",
                            modeCreate.checked ? onbGithubName.text
                                : onbRemote.text,
                            onbSchedule.checked)
                    }
                    Text {
                        text: "Config, packages and tray apps — never your documents, " +
                              "browser profiles or keys. Keep the repo private."
                        color: root.inkFaint; font.pixelSize: 11
                        wrapMode: Text.WordWrap; Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                    }
                }
            }
        }

        RowLayout {
        spacing: 0

        // ---------------- sidebar ----------------
        Rectangle {
            Layout.preferredWidth: 222
            Layout.fillHeight: true
            color: root.panel
            Rectangle { // hairline
                anchors.right: parent.right; width: 1; height: parent.height
                color: root.stroke
            }
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: 20
                spacing: 18

                RowLayout {
                    spacing: 12
                    Rectangle {
                        width: 42; height: 42; radius: 12
                        gradient: Gradient {
                            GradientStop { position: 0; color: root.accent }
                            GradientStop { position: 1; color: root.accent2 }
                        }
                        Kirigami.Icon {
                            anchors.centerIn: parent
                            width: 22; height: 22
                            source: "camera-photo"
                            color: "white"
                        }
                    }
                    ColumnLayout {
                        spacing: 0
                        Text { text: "Deskprint"; color: root.ink
                               font.pixelSize: 17; font.weight: Font.DemiBold }
                        Text { text: "desktop, remembered"; color: root.inkFaint
                               font.pixelSize: 11 }
                    }
                }

                Rectangle { Layout.fillWidth: true; height: 1; color: root.stroke }

                ColumnLayout {
                    spacing: 4
                    Text { text: "MACHINE"; color: root.inkFaint
                           font.pixelSize: 10; font.weight: Font.DemiBold
                           font.letterSpacing: 1.4 }
                    Text { text: backend.machine; color: root.inkDim
                           font.pixelSize: 13; lineHeight: 1.35 }
                }

                ColumnLayout {
                    spacing: 6
                    Text { text: "REMOTE"; color: root.inkFaint
                           font.pixelSize: 10; font.weight: Font.DemiBold
                           font.letterSpacing: 1.4 }
                    RowLayout {
                        spacing: 7
                        Rectangle {
                            width: 8; height: 8; radius: 4
                            color: backend.remote.indexOf("none") >= 0
                                   ? root.warn : root.good
                        }
                        Text {
                            text: backend.remote.indexOf("none") >= 0
                                  ? "Local only" : "Connected"
                            color: root.inkDim; font.pixelSize: 13
                        }
                    }
                    Text {
                        text: backend.remote
                        color: root.inkFaint; font.pixelSize: 11
                        wrapMode: Text.WordWrap
                        Layout.fillWidth: true
                    }
                }

                Item { Layout.fillHeight: true }

                GhostButton {
                    text: "Settings"
                    Layout.fillWidth: true
                    onClicked: settingsDialog.open()
                }

                Rectangle {
                    Layout.fillWidth: true
                    radius: 14; color: root.card; border.color: root.stroke
                    implicitHeight: schedCol.implicitHeight + 24
                    ColumnLayout {
                        id: schedCol
                        anchors.fill: parent; anchors.margins: 14
                        spacing: 4
                        RowLayout {
                            Layout.fillWidth: true
                            Text { text: "Auto-snapshot"; color: root.ink
                                   font.pixelSize: 13; font.weight: Font.Medium
                                   Layout.fillWidth: true }
                            Controls.Switch {
                                checked: backend.scheduleEnabled
                                onToggled: backend.toggleSchedule(checked)
                            }
                        }
                        Text { text: "Every 6 hours, pushed to git."
                               color: root.inkFaint; font.pixelSize: 11
                               wrapMode: Text.WordWrap; Layout.fillWidth: true }
                    }
                }
            }
        }

        // ---------------- main ----------------
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            anchors.margins: 0
            spacing: 0

            ColumnLayout {
                Layout.fillWidth: true
                Layout.margins: 28
                Layout.bottomMargin: 0
                spacing: 20

                // header
                RowLayout {
                    Layout.fillWidth: true
                    ColumnLayout {
                        spacing: 3
                        Layout.fillWidth: true
                        RowLayout {
                            spacing: 10
                            Rectangle {
                                width: 10; height: 10; radius: 5
                                color: backend.inSync ? root.good : root.warn
                                SequentialAnimation on opacity {
                                    running: !backend.inSync
                                    loops: Animation.Infinite
                                    NumberAnimation { to: 0.35; duration: 700 }
                                    NumberAnimation { to: 1; duration: 700 }
                                }
                            }
                            Text {
                                text: backend.headline
                                color: root.ink; font.pixelSize: 26
                                font.weight: Font.DemiBold
                            }
                        }
                        Text { text: backend.subline; color: root.inkDim
                               font.pixelSize: 13 }
                    }
                    GhostButton {
                        text: "Refresh"
                        onClicked: backend.refresh()
                    }
                    Controls.Button {
                        id: captureBtn
                        text: backend.busy ? "Capturing…" : "Capture now"
                        enabled: !backend.busy
                        font.pixelSize: 13; font.weight: Font.DemiBold
                        padding: 10; leftPadding: 18; rightPadding: 18
                        contentItem: Text {
                            text: captureBtn.text; color: "white"
                            font: captureBtn.font
                            horizontalAlignment: Text.AlignHCenter
                            verticalAlignment: Text.AlignVCenter
                        }
                        background: Rectangle {
                            radius: 11
                            opacity: captureBtn.enabled ? 1 : 0.55
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0; color: root.accent }
                                GradientStop { position: 1; color: root.accent2 }
                            }
                        }
                        onClicked: backend.capture(pushCheck.checked)
                    }
                }

                Flow {
                    Layout.fillWidth: true
                    spacing: 10
                    Repeater {
                        model: backend.stats
                        Chip { label: modelData.label; value: modelData.value }
                    }
                    Controls.CheckBox {
                        id: pushCheck
                        text: "push after capture"
                        checked: backend.pushDefault
                        font.pixelSize: 12
                        contentItem: Text {
                            text: pushCheck.text; color: root.inkDim
                            font: pushCheck.font
                            leftPadding: pushCheck.indicator.width + 8
                            verticalAlignment: Text.AlignVCenter
                        }
                    }
                }
            }

            // timeline + detail
            RowLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.margins: 28
                Layout.topMargin: 22
                spacing: 22

                ColumnLayout {
                    Layout.preferredWidth: 300
                    Layout.maximumWidth: 310
                    Layout.fillHeight: true
                    spacing: 10
                    Text { text: "TIMELINE"; color: root.inkFaint
                           font.pixelSize: 10; font.weight: Font.DemiBold
                           font.letterSpacing: 1.4 }
                    ListView {
                        id: timelineView
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 8
                        model: backend.timeline
                        delegate: Rectangle {
                            width: timelineView.width
                            height: 78
                            radius: 14
                            color: ListView.isCurrentItem ? root.cardHover : root.card
                            border.color: ListView.isCurrentItem
                                          ? root.accent : root.stroke
                            Behavior on color { ColorAnimation { duration: 120 } }
                            RowLayout {
                                anchors.fill: parent
                                anchors.margins: 14
                                spacing: 12
                                ColumnLayout {
                                    spacing: 2
                                    Layout.fillWidth: true
                                    Text { text: modelData.date; color: root.ink
                                           font.pixelSize: 14
                                           font.weight: Font.Medium }
                                    Text { text: modelData.size + " · " + modelData.config_files + " configs · " + modelData.packages + " pkgs"
                                           color: root.inkDim; font.pixelSize: 11 }
                                    Text { text: modelData.title; color: root.inkFaint
                                           font.pixelSize: 11
                                           elide: Text.ElideRight
                                           Layout.fillWidth: true }
                                }
                                Text { text: modelData.hash; color: root.inkFaint
                                       font.pixelSize: 11; font.family: "monospace" }
                            }
                            MouseArea {
                                anchors.fill: parent
                                onClicked: {
                                    timelineView.currentIndex = index
                                    backend.selectSnapshot(index)
                                }
                            }
                        }
                        Text {
                            anchors.centerIn: parent
                            visible: timelineView.count === 0
                            text: "No snapshots yet"
                            color: root.inkFaint; font.pixelSize: 13
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.minimumWidth: 330
                    Layout.fillHeight: true
                    spacing: 10
                    Text { text: "SNAPSHOT"; color: root.inkFaint
                           font.pixelSize: 10; font.weight: Font.DemiBold
                           font.letterSpacing: 1.4 }
                    Rectangle {
                        Layout.fillWidth: true
                        radius: 14; color: root.card; border.color: root.stroke
                        implicitHeight: detailCol.implicitHeight + 28
                        ColumnLayout {
                            id: detailCol
                            anchors.fill: parent; anchors.margins: 16
                            spacing: 12
                            Text {
                                text: backend.detail; color: root.inkDim
                                font.pixelSize: 13; lineHeight: 1.45
                                wrapMode: Text.WordWrap
                                Layout.fillWidth: true
                            }
                            Flow {
                                Layout.fillWidth: true
                                spacing: 10
                                Controls.CheckBox {
                                    id: restorePkgs; text: "packages"; checked: true
                                    font.pixelSize: 12
                                    contentItem: Text {
                                        text: restorePkgs.text; color: root.inkDim
                                        font: restorePkgs.font
                                        leftPadding: restorePkgs.indicator.width + 7
                                        verticalAlignment: Text.AlignVCenter
                                    }
                                }
                                Controls.CheckBox {
                                    id: restoreCfgs; text: "config + services"
                                    checked: true; font.pixelSize: 12
                                    contentItem: Text {
                                        text: restoreCfgs.text; color: root.inkDim
                                        font: restoreCfgs.font
                                        leftPadding: restoreCfgs.indicator.width + 7
                                        verticalAlignment: Text.AlignVCenter
                                    }
                                }
                                GhostButton {
                                    text: "Restore plan"
                                    enabled: !backend.busy
                                    onClicked: backend.restorePlan()
                                }
                                GhostButton {
                                    text: "What changed?"
                                    enabled: !backend.busy
                                    onClicked: backend.showDiff()
                                }
                                GhostButton {
                                    text: "Verify"
                                    enabled: !backend.busy
                                    onClicked: backend.runVerify()
                                }
                                GhostButton {
                                    text: "Export report"
                                    enabled: !backend.busy
                                    onClicked: backend.exportReport()
                                }
                                Controls.Button {
                                    id: restoreBtn
                                    text: "Restore…"
                                    enabled: !backend.busy
                                    font.pixelSize: 13; font.weight: Font.Medium
                                    padding: 9; leftPadding: 16; rightPadding: 16
                                    contentItem: Text {
                                        text: restoreBtn.text; color: root.warn
                                        font: restoreBtn.font
                                        horizontalAlignment: Text.AlignHCenter
                                        verticalAlignment: Text.AlignVCenter
                                    }
                                    background: Rectangle {
                                        radius: 10; color: "transparent"
                                        border.color: root.warn
                                        opacity: restoreBtn.hovered ? 1 : 0.65
                                    }
                                    onClicked: confirmDialog.open()
                                }
                            }
                        }
                    }
                    Text { text: "LOG"; color: root.inkFaint
                           font.pixelSize: 10; font.weight: Font.DemiBold
                           font.letterSpacing: 1.4 }
                    Rectangle {
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        radius: 14; color: "#0a0c10"; border.color: root.stroke
                        Controls.ScrollView {
                            anchors.fill: parent; anchors.margins: 6
                            Controls.TextArea {
                                text: backend.log.length > 0
                                      ? backend.log
                                      : "Ready. Capture, diff and restore output lands here."
                                readOnly: true
                                wrapMode: TextEdit.Wrap
                                color: backend.log.length > 0
                                       ? root.inkDim : root.inkFaint
                                font.family: "monospace"; font.pixelSize: 12
                                background: null
                            }
                        }
                    }
                }
            }
        }
    }

    } // StackLayout

    Kirigami.Dialog {
        id: settingsDialog
        title: "Settings"
        standardButtons: Kirigami.Dialog.Ok | Kirigami.Dialog.Cancel
        property var cfg: ({})
        onOpened: {
            cfg = JSON.parse(backend.settingsJson)
            setRemote.text = cfg.remote || ""
            setHours.currentIndex = [0,1,3,6,12,24].indexOf(cfg.schedule_hours)
            setPush.checked = cfg.push_after_capture
            setShot.checked = cfg.capture_screenshot
            setEtc.checked = cfg.include_etc
            setPlasmoids.checked = cfg.include_plasmoids
            setNotify.checked = cfg.notify_on_capture
            setSizeWarn.value = cfg.size_warn_mb
            setAccent.currentIndex =
                ["violet","blue","green","orange","pink"].indexOf(cfg.accent)
            setTray.checked = cfg.tray_autostart
            setExtra.text = cfg.extra_paths || ""
        }
        onAccepted: backend.saveSettingsJson(JSON.stringify({
            remote: setRemote.text,
            schedule_hours: [0,1,3,6,12,24][setHours.currentIndex],
            push_after_capture: setPush.checked,
            capture_screenshot: setShot.checked,
            include_etc: setEtc.checked,
            include_plasmoids: setPlasmoids.checked,
            notify_on_capture: setNotify.checked,
            size_warn_mb: setSizeWarn.value,
            accent: ["violet","blue","green","orange","pink"][setAccent.currentIndex],
            tray_autostart: setTray.checked,
            extra_paths: setExtra.text
        }))

        component Section: Text {
            color: root.inkFaint; font.pixelSize: 10
            font.weight: Font.DemiBold; font.letterSpacing: 1.4
        }
        component ToggleRow: RowLayout {
            property string label
            property alias checked: sw.checked
            Layout.fillWidth: true
            Text { text: label; color: root.ink; font.pixelSize: 13
                   Layout.fillWidth: true }
            Controls.Switch { id: sw }
        }

        Controls.ScrollView {
            width: 500
            height: 520
            ColumnLayout {
                width: 480
                spacing: 12

                Section { text: "SYNC" }
                Controls.TextField {
                    id: setRemote
                    placeholderText: "git@github.com:you/deskprint-snapshot.git"
                    Layout.fillWidth: true
                }
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Auto-snapshot interval"; color: root.ink
                           font.pixelSize: 13; Layout.fillWidth: true }
                    Controls.ComboBox {
                        id: setHours
                        model: ["Off", "Every hour", "Every 3 hours",
                                "Every 6 hours", "Every 12 hours", "Daily"]
                    }
                }
                ToggleRow { id: setPush; label: "Push after capture by default" }

                Section { text: "CAPTURE" }
                ToggleRow { id: setShot
                            label: "Include desktop screenshot (desktop.png)" }
                ToggleRow { id: setEtc; label: "Include curated /etc files" }
                ToggleRow { id: setPlasmoids; label: "Include plasmoid/widget code" }
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Warn if snapshot exceeds (MB)"
                           color: root.ink; font.pixelSize: 13
                           Layout.fillWidth: true }
                    Controls.SpinBox {
                        id: setSizeWarn; from: 0; to: 500; stepSize: 5
                    }
                }
                Text { text: "Extra paths to capture (one per line, relative to ~)"
                       color: root.inkDim; font.pixelSize: 12 }
                Controls.TextArea {
                    id: setExtra
                    placeholderText: ".config/some-app/settings.conf"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 64
                    font.family: "monospace"; font.pixelSize: 12
                }

                Section { text: "NOTIFICATIONS & APP" }
                ToggleRow { id: setNotify
                            label: "Notify after each snapshot" }
                ToggleRow { id: setTray
                            label: "Start Deskprint tray at login" }
                RowLayout {
                    Layout.fillWidth: true
                    Text { text: "Accent colour"; color: root.ink
                           font.pixelSize: 13; Layout.fillWidth: true }
                    Controls.ComboBox {
                        id: setAccent
                        model: ["Violet", "Blue", "Green", "Orange", "Pink"]
                    }
                }
                GhostButton {
                    text: "Run doctor (health check)"
                    onClicked: { settingsDialog.close(); backend.runDoctor() }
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
