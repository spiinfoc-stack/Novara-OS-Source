import QtQuick 2.15
import QtQuick.Layouts 1.15
import org.kde.plasma.plasmoid 2.0
import org.kde.plasma.core 2.0 as PlasmaCore
import org.kde.plasma.components 3.0 as PlasmaComponents

// Indicateur CPU / RAM discret. Une seule lecture légère de /proc toutes les 5 secondes.
Item {
    id: root
    property string text: "CPU … · RAM …"
    Plasmoid.preferredRepresentation: Plasmoid.fullRepresentation
    Layout.minimumWidth: lab.implicitWidth + PlasmaCore.Units.largeSpacing * 2
    Layout.preferredWidth: Layout.minimumWidth

    PlasmaCore.DataSource {
        id: exec
        engine: "executable"
        interval: 5000
        connectedSources: ["novara-sysstat"]
        onNewData: if (data["exit code"] === 0) root.text = data["stdout"].trim()
    }
    PlasmaComponents.Label {
        id: lab
        anchors.centerIn: parent
        text: root.text
        opacity: 0.8
        font.pixelSize: PlasmaCore.Theme.smallestFont.pixelSize + 1
    }
}
