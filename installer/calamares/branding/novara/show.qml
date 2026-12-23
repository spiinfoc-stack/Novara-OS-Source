import QtQuick 2.0
import calamares.slideshow 1.0

/* Diaporama de l'installation en plein écran, sur fond sombre. */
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

    // Plein écran : l'image remplit toute la zone (pendant l'installation Calamares masque la barre latérale
    // et la navigation, ne reste que la barre de progression avec son pourcentage).
    Component {
        id: framed
        Item {
            property alias src: pic.source
            anchors.fill: parent
            Image {
                id: pic
                anchors.fill: parent
                fillMode: Image.PreserveAspectCrop
                smooth: true
            }
        }
    }

    Slide { Loader { anchors.fill: parent; sourceComponent: framed; onLoaded: item.src = "slide1.png" } }
    Slide { Loader { anchors.fill: parent; sourceComponent: framed; onLoaded: item.src = "slide2.png" } }
    Slide { Loader { anchors.fill: parent; sourceComponent: framed; onLoaded: item.src = "slide3.png" } }
    Slide { Loader { anchors.fill: parent; sourceComponent: framed; onLoaded: item.src = "slide4.png" } }
}
