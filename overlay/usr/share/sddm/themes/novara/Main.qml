import QtQuick 2.12
import QtQuick.Controls 2.12
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1280
    height: 720
    color: "#1a0510"

    property color accent: config.accent ? config.accent : "#e0245e"

    TextConstants { id: textConstants }

    Connections {
        target: sddm
        onLoginFailed: { message.text = textConstants.loginFailed; password.text = "" }
    }

    Image {
        anchors.fill: parent
        source: config.background
        fillMode: Image.PreserveAspectCrop
    }

    Rectangle {
        id: card
        width: 400
        height: 440
        radius: 24
        anchors.centerIn: parent
        color: "#66200a18"
        border.color: "#33ffffff"
        border.width: 1

        Column {
            anchors.centerIn: parent
            spacing: 14
            width: parent.width - 64

            Image {
                source: "/usr/share/icons/hicolor/128x128/apps/novara-logo.png"
                width: 96; height: 96
                anchors.horizontalCenter: parent.horizontalCenter
            }
            Text {
                text: "Novara"
                color: "white"
                font.pixelSize: 28
                font.weight: Font.DemiBold
                anchors.horizontalCenter: parent.horizontalCenter
            }
            ComboBox {
                id: user
                width: parent.width
                model: userModel
                textRole: "name"
                currentIndex: userModel.lastIndex
            }
            TextField {
                id: password
                width: parent.width
                placeholderText: "Mot de passe"
                echoMode: TextInput.Password
                focus: true
                onAccepted: sddm.login(user.currentText, password.text, session.currentIndex)
            }
            ComboBox {
                id: session
                width: parent.width
                model: sessionModel
                textRole: "name"
                currentIndex: sessionModel.lastIndex
            }
            Button {
                width: parent.width
                text: "Se connecter"
                onClicked: sddm.login(user.currentText, password.text, session.currentIndex)
            }
            Text {
                id: message
                color: "#ff8fa8"
                text: ""
                anchors.horizontalCenter: parent.horizontalCenter
            }
        }
    }

    Row {
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        anchors.margins: 24
        spacing: 12
        Button { text: "Redémarrer"; visible: sddm.canReboot;   onClicked: sddm.reboot() }
        Button { text: "Éteindre";   visible: sddm.canPowerOff; onClicked: sddm.powerOff() }
    }

    Text {
        id: clock
        anchors.top: parent.top
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.topMargin: 32
        color: "white"
        font.pixelSize: 22
        text: Qt.formatDateTime(new Date(), "dddd d MMMM  HH:mm")
        Timer { interval: 1000; running: true; repeat: true; onTriggered: clock.text = Qt.formatDateTime(new Date(), "dddd d MMMM  HH:mm") }
    }

    Component.onCompleted: password.forceActiveFocus()
}
