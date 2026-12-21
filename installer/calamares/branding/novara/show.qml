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

    Component {
        id: framed
        Rectangle {
            property alias src: pic.source
            anchors.fill: parent
            gradient: Gradient {
                GradientStop { position: 0.0; color: "#0a0709" }
                GradientStop { position: 1.0; color: "#1a0a14" }
            }
            Rectangle {
                id: frame
                anchors.centerIn: parent
                width: Math.min(parent.width * 0.74, parent.height * 0.74 * 16 / 9)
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
}
