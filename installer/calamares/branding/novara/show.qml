import QtQuick 2.0
import calamares.slideshow 1.0

/* Diaporama de l'installation : image 16:9 encadrée, plus petite que le panneau, sur fond sombre dégradé. */
Presentation {
    id: presentation

    Timer {
        interval: 8000
        running: true
        repeat: true
        onTriggered: presentation.goToNextSlide()
    }

    // Fond sombre plus grand que la zone visible : aucune bande blanche, quelle que soit la taille donnée par Calamares.
    Rectangle {
        z: -100
        anchors.centerIn: parent
        width: parent.width * 2
        height: parent.height * 2
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0a0709" }
            GradientStop { position: 1.0; color: "#1a0a14" }
        }
    }

    Component {
        id: framed
        Item {
            property alias src: pic.source
            anchors.fill: parent
            Rectangle {
                id: frame
                anchors.centerIn: parent
                width: Math.min(640, parent.width * 0.62)
                height: width * 9 / 16
                color: "#050305"
                radius: 10
                border.color: "#3a1a2c"
                border.width: 1
                Image {
                    id: pic
                    anchors.fill: parent
                    anchors.margins: 3
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                }
            }
        }
    }

    Slide { Loader { anchors.fill: parent; sourceComponent: framed; onLoaded: item.src = "slide1.png" } }
    Slide { Loader { anchors.fill: parent; sourceComponent: framed; onLoaded: item.src = "slide2.png" } }
    Slide { Loader { anchors.fill: parent; sourceComponent: framed; onLoaded: item.src = "slide3.png" } }
    Slide { Loader { anchors.fill: parent; sourceComponent: framed; onLoaded: item.src = "slide4.png" } }
}
