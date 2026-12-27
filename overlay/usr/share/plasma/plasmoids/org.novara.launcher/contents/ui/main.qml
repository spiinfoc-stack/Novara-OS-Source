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
    readonly property int iconPx: plasmoid.configuration.iconpx > 0 ? plasmoid.configuration.iconpx : PlasmaCore.Units.iconSizes.smallMedium
    Plasmoid.preferredRepresentation: Plasmoid.fullRepresentation
    Layout.minimumWidth: iconPx + PlasmaCore.Units.largeSpacing
    Layout.preferredWidth: lbl.length > 0 ? PlasmaCore.Units.gridUnit * 10 : iconPx + PlasmaCore.Units.largeSpacing * 1.5

    PlasmaCore.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: disconnectSource(sourceName)
    }

    // --- Pastille du nombre de notifications (uniquement sur le bouton du Centre de contrôle) ---
    // Le démon écrit un fichier « n<k> » dans $XDG_RUNTIME_DIR/novara-notif : un renommage = changement détecté instantanément par le
    // modèle de dossier (inotify). Un relevé léger toutes les 3 s sert de filet de sécurité.
    readonly property bool isQuick: plasmoid.configuration.badge === true || String(plasmoid.configuration.badge) === "true"
    property int notifCount: 0
    property var flm: null
    function setCount(n) { notifCount = (isNaN(n) || n < 0) ? 0 : n }
    function recount() {
        if (flm && flm.count > 0) {
            var f = String(flm.get(0, "fileName"))
            setCount(parseInt(f.substring(1)))
        } else if (flm && flm.status === 1) {
            setCount(0)
        }
    }
    PlasmaCore.DataSource {
        id: dirSrc
        engine: "executable"
        connectedSources: root.isQuick ? ["d=\"${XDG_RUNTIME_DIR:-/tmp}/novara-notif\"; mkdir -p \"$d\"; echo \"$d\""] : []
        onNewData: {
            var d = String(data["stdout"]).trim()
            disconnectSource(sourceName)
            if (d.length === 0) return
            try {
                root.flm = Qt.createQmlObject('import QtQuick 2.15; import Qt.labs.folderlistmodel 2.15; FolderListModel { nameFilters: ["n*"]; showDirs: false }', root, "novaraNotifModel")
                root.flm.folder = "file://" + d
                root.flm.countChanged.connect(root.recount)
                root.flm.rowsInserted.connect(root.recount)
                root.flm.rowsRemoved.connect(root.recount)
                root.flm.modelReset.connect(root.recount)
                root.flm.statusChanged.connect(root.recount)
            } catch (e) { root.flm = null }   // module absent : le relevé toutes les 3 s suffit
        }
    }
    PlasmaCore.DataSource {
        id: pollSrc
        engine: "executable"
        interval: 3000
        connectedSources: root.isQuick ? ["cat \"${XDG_RUNTIME_DIR:-/tmp}/novara-notif/count\" 2>/dev/null || echo 0"] : []
        onNewData: if (data["exit code"] === 0) root.setCount(parseInt(String(data["stdout"]).trim()))
    }

    Rectangle {
        anchors.fill: parent
        anchors.margins: Math.round(PlasmaCore.Units.smallSpacing)
        radius: root.lbl.length > 0 ? height / 2 : PlasmaCore.Units.smallSpacing * 2.5
        border.width: root.lbl.length > 0 ? 1 : 0
        border.color: Qt.rgba(1, 1, 1, root.lbl.length > 0 ? 0.26 : 0.12)
        color: Qt.rgba(1, 1, 1, mouse.pressed ? 0.22 : (mouse.containsMouse ? 0.15 : (root.lbl.length > 0 ? 0.15 : 0.0)))
        Behavior on color { ColorAnimation { duration: 110 } }
        scale: mouse.pressed ? 0.92 : (mouse.containsMouse ? 1.04 : 1.0)
        Behavior on scale { NumberAnimation { duration: 120; easing.type: Easing.OutCubic } }
        RowLayout {
            anchors.centerIn: parent
            spacing: PlasmaCore.Units.smallSpacing
            PlasmaCore.IconItem {
                id: ico
                source: plasmoid.configuration.icon
                Layout.preferredHeight: root.iconPx
                Layout.preferredWidth: root.iconPx
                Rectangle {   // rond blanc, chiffre noir ; absent s'il n'y a aucune notification
                    id: badge
                    visible: root.isQuick && opacity > 0
                    opacity: root.notifCount > 0 ? 1 : 0
                    scale: root.notifCount > 0 ? 1 : 0.4
                    Behavior on opacity { NumberAnimation { duration: 140 } }
                    Behavior on scale { NumberAnimation { duration: 160; easing.type: Easing.OutBack } }
                    width: Math.max(height, num.implicitWidth + 6)
                    height: Math.round(PlasmaCore.Units.gridUnit * 0.95)
                    radius: height / 2
                    color: "#ffffff"
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.rightMargin: -Math.round(width / 3)
                    anchors.topMargin: -Math.round(height / 3)
                    Text {
                        id: num
                        anchors.centerIn: parent
                        text: root.notifCount > 9 ? "9+" : String(root.notifCount)
                        color: "#000000"
                        font.bold: true
                        font.pixelSize: Math.round(parent.height * 0.68)
                    }
                }
            }
            PlasmaComponents.Label {
                visible: root.lbl.length > 0
                text: root.lbl
                opacity: 0.95
                font.weight: Font.Medium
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
