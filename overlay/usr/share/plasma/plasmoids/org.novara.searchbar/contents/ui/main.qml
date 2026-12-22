import QtQuick 2.15
import QtQuick.Layouts 1.15
import org.kde.plasma.plasmoid 2.0
import org.kde.plasma.core 2.0 as PlasmaCore
import org.kde.plasma.components 3.0 as PlasmaComponents

// Champ de recherche de la barre des tâches : ouvre la recherche Plasma (applications, fichiers, réglages).
Item {
    id: root
    Plasmoid.preferredRepresentation: Plasmoid.fullRepresentation
    Layout.minimumWidth: PlasmaCore.Units.gridUnit * 9
    Layout.preferredWidth: PlasmaCore.Units.gridUnit * 14
    Layout.maximumWidth: PlasmaCore.Units.gridUnit * 18

    PlasmaCore.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: disconnectSource(sourceName)
    }
    function openSearch() {
        exec.connectSource("qdbus org.kde.krunner /App org.kde.krunner.App.display")
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: Math.round(PlasmaCore.Units.smallSpacing)
        radius: height / 2
        color: Qt.rgba(1, 1, 1, mouse.containsMouse ? 0.16 : 0.09)
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.14)
        Behavior on color { ColorAnimation { duration: 120 } }

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: PlasmaCore.Units.largeSpacing
            anchors.rightMargin: PlasmaCore.Units.largeSpacing
            spacing: PlasmaCore.Units.smallSpacing
            PlasmaCore.IconItem {
                source: "edit-find"
                Layout.preferredHeight: PlasmaCore.Units.iconSizes.small
                Layout.preferredWidth: PlasmaCore.Units.iconSizes.small
            }
            PlasmaComponents.Label {
                Layout.fillWidth: true
                text: i18nd("plasma_applet_org.novara.searchbar", "Search")
                opacity: 0.75
                elide: Text.ElideRight
            }
        }
        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.openSearch()
        }
    }
}
