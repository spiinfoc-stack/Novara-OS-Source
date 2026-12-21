import io.calamares.ui 1.0
import io.calamares.core 1.0
import QtQuick 2.3
import QtQuick.Layouts 1.3

/* Barre latérale Novara : chronologie verticale avec barre de progression qui se remplit à chaque étape. */
Rectangle {
    id: sideBar
    color: "#070507"

    Rectangle {  // liseré droit dégradé
        anchors.right: parent.right
        width: 1
        height: parent.height
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#00e0245e" }
            GradientStop { position: 0.5; color: "#66e0245e" }
            GradientStop { position: 1.0; color: "#008e2de2" }
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 0
        spacing: 0

        Image {
            Layout.topMargin: 26
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 44
            Layout.preferredHeight: 44
            source: "file:/" + Branding.imagePath(Branding.ProductIcon)
            fillMode: Image.PreserveAspectFit
            smooth: true
        }
        Text {
            Layout.topMargin: 10
            Layout.alignment: Qt.AlignHCenter
            text: "NOVARA OS"
            color: "#ece4e8"
            font.pixelSize: 13
            font.letterSpacing: 4
        }
        Item { Layout.preferredHeight: 34 }

        Item {
            id: steps
            Layout.fillWidth: true
            Layout.preferredHeight: stepsColumn.height
            property int rowH: 46
            property int total: Math.max(1, stepRepeater.count - 1)
            property real progress: Math.max(0, Math.min(1, ViewManager.currentStepIndex / total))

            Rectangle {  // rail
                x: 31
                y: steps.rowH / 2
                width: 3
                height: (stepRepeater.count - 1) * steps.rowH
                radius: 2
                color: "#1d1219"
            }
            Rectangle {  // progression
                x: 31
                y: steps.rowH / 2
                width: 3
                radius: 2
                height: (stepRepeater.count - 1) * steps.rowH * steps.progress
                gradient: Gradient {
                    GradientStop { position: 0.0; color: "#e0245e" }
                    GradientStop { position: 1.0; color: "#8e2de2" }
                }
                Behavior on height { NumberAnimation { duration: 450; easing.type: Easing.InOutQuad } }
            }

            Column {
                id: stepsColumn
                width: parent.width
                Repeater {
                    id: stepRepeater
                    model: ViewManager
                    Item {
                        width: stepsColumn.width
                        height: steps.rowH
                        property bool done: index < ViewManager.currentStepIndex
                        property bool current: index === ViewManager.currentStepIndex
                        Rectangle {
                            id: dot
                            x: 32.5 - width / 2
                            anchors.verticalCenter: parent.verticalCenter
                            width: current ? 16 : 11
                            height: width
                            radius: width / 2
                            color: done ? "#e0245e" : (current ? "#0a0709" : "#0a0709")
                            border.width: 2
                            border.color: done || current ? "#e0245e" : "#3a2634"
                            Behavior on width { NumberAnimation { duration: 250 } }
                            Rectangle {  // cœur lumineux de l'étape en cours
                                anchors.centerIn: parent
                                width: 6
                                height: 6
                                radius: 3
                                color: "#ff4d8d"
                                visible: current
                            }
                        }
                        Text {
                            anchors.left: parent.left
                            anchors.leftMargin: 60
                            anchors.right: parent.right
                            anchors.rightMargin: 8
                            anchors.verticalCenter: parent.verticalCenter
                            text: display
                            elide: Text.ElideRight
                            font.pixelSize: current ? 15 : 13
                            font.bold: current
                            color: current ? "#ffffff" : (done ? "#cdbcc6" : "#6b5a64")
                        }
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }

        Text {
            Layout.alignment: Qt.AlignHCenter
            Layout.bottomMargin: 18
            text: Branding.string(Branding.VersionedName)
            color: "#6b5a64"
            font.pixelSize: 11
        }
    }
}
