import QtQuick 2.15
import QtQuick.Layouts 1.15
import org.kde.plasma.plasmoid 2.0
import org.kde.plasma.core 2.0 as PlasmaCore
import org.kde.plasma.components 3.0 as PlasmaComponents

// Bouton de barre des tâches Novara : une icône (et un libellé facultatif) qui lance une commande Novara.
// Réglages : icon, command, label (écrits par novara-layout.js).
Item {
    id: root
    property string cmd: plasmoid.configuration.command
    property string lbl: plasmoid.configuration.label
    Plasmoid.preferredRepresentation: Plasmoid.fullRepresentation
    Layout.minimumWidth: PlasmaCore.Units.iconSizes.medium + PlasmaCore.Units.largeSpacing
    Layout.preferredWidth: lbl.length > 0 ? PlasmaCore.Units.gridUnit * 10 : PlasmaCore.Units.iconSizes.medium + PlasmaCore.Units.largeSpacing * 1.5

    PlasmaCore.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: disconnectSource(sourceName)
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: Math.round(PlasmaCore.Units.smallSpacing)
        radius: root.lbl.length > 0 ? height / 2 : PlasmaCore.Units.smallSpacing * 2.5
        border.width: root.lbl.length > 0 ? 1 : 0
        border.color: Qt.rgba(1, 1, 1, 0.12)
        color: Qt.rgba(1, 1, 1, mouse.pressed ? 0.22 : (mouse.containsMouse ? 0.15 : (root.lbl.length > 0 ? 0.08 : 0.0)))
        Behavior on color { ColorAnimation { duration: 110 } }
        scale: mouse.pressed ? 0.92 : (mouse.containsMouse ? 1.04 : 1.0)
        Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
        RowLayout {
            anchors.centerIn: parent
            spacing: PlasmaCore.Units.smallSpacing
            PlasmaCore.IconItem {
                source: plasmoid.configuration.icon
                Layout.preferredHeight: PlasmaCore.Units.iconSizes.smallMedium
                Layout.preferredWidth: PlasmaCore.Units.iconSizes.smallMedium
            }
            PlasmaComponents.Label {
                visible: root.lbl.length > 0
                text: root.lbl
                opacity: 0.8
            }
        }
        MouseArea {
            id: mouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: exec.connectSource(root.cmd)
        }
    }
}
