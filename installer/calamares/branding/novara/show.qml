import QtQuick 2.0
import calamares.slideshow 1.0

Presentation {
    id: presentation

    Timer {
        interval: 6000
        running: true
        repeat: true
        onTriggered: presentation.goToNextSlide()
    }

    Slide {
        Rectangle { anchors.fill: parent; color: "#1e0914" }
        Text {
            anchors.centerIn: parent
            horizontalAlignment: Text.AlignHCenter
            color: "#f5eef2"
            font.pixelSize: 28
            text: "Bienvenue dans Novara OS\nInstallation en cours…"
        }
    }
    Slide {
        Rectangle { anchors.fill: parent; color: "#2a0e24" }
        Text {
            anchors.centerIn: parent
            horizontalAlignment: Text.AlignHCenter
            color: "#f5eef2"
            font.pixelSize: 24
            text: "Aucune télémétrie.\nVos données restent sur votre machine."
        }
    }
}
