import QtQuick 2.12
import QtQuick.Controls 2.12

// Écran de connexion Novara : écran de verrouillage minimal (grande horloge + date), puis saisie après interaction.
// Le champ mot de passe a toujours le focus : taper directement fonctionne, une touche ou un clic révèle la saisie.
Rectangle {
    id: root
    width: 1280
    height: 720
    color: "#0a0709"

    property color accent: config.accent ? config.accent : "#e0245e"
    property bool unlockStage: false
    property int userIdx: userModel.lastIndex >= 0 ? userModel.lastIndex : 0
    property string curName: ""
    property string curReal: ""
    property string curIcon: ""

    function pickUser(i) {
        if (i < 0 || i >= userModel.count) return
        userIdx = i
        var idx = userModel.index(i, 0)
        curName = userModel.data(idx, Qt.UserRole + 1)
        curReal = userModel.data(idx, Qt.UserRole + 2)
        curIcon = userModel.data(idx, Qt.UserRole + 4)
    }

    Connections {
        target: sddm
        onLoginFailed: { message.text = "Mot de passe incorrect"; password.text = ""; password.forceActiveFocus() }
    }

    Image {
        anchors.fill: parent
        source: config.background
        fillMode: Image.PreserveAspectCrop
    }
    Rectangle {          // voile sombre : lisibilité quel que soit le fond d'écran
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#55000000" }
            GradientStop { position: 1.0; color: root.unlockStage ? "#cc0a0508" : "#88000000" }
        }
        Behavior on opacity { NumberAnimation { duration: 250 } }
    }

    MouseArea { anchors.fill: parent; onClicked: { root.unlockStage = true; password.forceActiveFocus() } }

    // --- Heure et date ---
    Column {
        id: clockBlock
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.unlockStage ? parent.height * 0.08 : parent.height * 0.26
        spacing: 2
        Behavior on y { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
        Text {
            id: bigClock
            anchors.horizontalCenter: parent.horizontalCenter
            color: "white"
            font.pixelSize: root.unlockStage ? root.height * 0.085 : root.height * 0.15
            font.weight: Font.Light
            text: Qt.formatTime(new Date(), "HH:mm")
            Behavior on font.pixelSize { NumberAnimation { duration: 350; easing.type: Easing.OutCubic } }
        }
        Text {
            id: dateText
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#f0e2e8"
            font.pixelSize: root.height * 0.03
            text: Qt.formatDate(new Date(), "dddd d MMMM yyyy")
        }
        Timer {
            interval: 1000; running: true; repeat: true
            onTriggered: { var d = new Date(); bigClock.text = Qt.formatTime(d, "HH:mm"); dateText.text = Qt.formatDate(d, "dddd d MMMM yyyy") }
        }
    }


    // --- Cartes en verre (écran d'accueil) : calendrier du mois et horloges du monde ---
    Rectangle {
        id: calCard
        opacity: 0
        Component.onCompleted: opacity = 1
        Behavior on opacity { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
        visible: !root.unlockStage
        x: 40; y: root.height * 0.30; width: 230; height: 210; radius: 18
        color: "#26ffffff"; border.color: "#30ffffff"; border.width: 1
        property date now: new Date()
        property int first: (new Date(now.getFullYear(), now.getMonth(), 1).getDay() + 6) % 7
        property int days: new Date(now.getFullYear(), now.getMonth() + 1, 0).getDate()
        Text { x: 14; y: 10; color: "white"; font.pixelSize: 14; font.weight: Font.DemiBold; text: Qt.formatDate(calCard.now, "MMMM yyyy") }
        Grid {
            x: 12; y: 40; columns: 7; spacing: 0
            Repeater {
                model: 7 + calCard.first + calCard.days
                delegate: Rectangle {
                    width: 29; height: 24; radius: 12
                    property int d: index - 7 - calCard.first + 1
                    color: index >= 7 && d === calCard.now.getDate() ? root.accent : "transparent"
                    Text {
                        anchors.centerIn: parent; font.pixelSize: 11; color: index < 7 ? "#b0ffffff" : "white"
                        text: index < 7 ? ["L","M","M","J","V","S","D"][index] : (d >= 1 ? d : "")
                    }
                }
            }
        }
    }
    Rectangle {
        id: worldCard
        opacity: 0
        Component.onCompleted: opacity = 1
        Behavior on opacity { NumberAnimation { duration: 700; easing.type: Easing.OutCubic } }
        visible: !root.unlockStage
        x: root.width - 270; y: root.height * 0.30; width: 230; height: 118; radius: 18
        color: "#26ffffff"; border.color: "#30ffffff"; border.width: 1
        function at(off) {
            var d = new Date(), t = new Date(d.getTime() + d.getTimezoneOffset() * 60000 + off * 3600000)
            return Qt.formatTime(t, "HH:mm")
        }
        property string tick: ""
        Timer { interval: 20000; running: true; repeat: true; triggeredOnStart: true; onTriggered: worldCard.tick = Qt.formatTime(new Date(), "HH:mm") }
        Column {
            x: 16; y: 12; spacing: 8
            Text { text: "Horloges du monde"; color: "#b0ffffff"; font.pixelSize: 12 }
            Repeater {
                model: [ { n: "Paris", o: 1 }, { n: "New York", o: -5 }, { n: "Tokyo", o: 9 } ]
                delegate: Row {
                    spacing: 0
                    Text { width: 130; text: modelData.n; color: "white"; font.pixelSize: 13 }
                    Text { text: worldCard.tick.length > 0 ? worldCard.at(modelData.o) : ""; color: "white"; font.pixelSize: 13 }
                }
            }
        }
    }

    // --- Saisie ---
    Column {
        id: loginBlock
        anchors.horizontalCenter: parent.horizontalCenter
        y: parent.height * 0.40
        spacing: 14
        width: 340
        opacity: root.unlockStage ? 1 : 0
        visible: opacity > 0
        Behavior on opacity { NumberAnimation { duration: 250 } }

        Rectangle {
            id: avatar
            width: 120; height: 120; radius: 60
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#3a1a2c"
            border.color: "#55ffffff"; border.width: 2
            clip: true
            Image {
                id: avatarImg
                anchors.fill: parent
                source: root.curIcon
                fillMode: Image.PreserveAspectCrop
                visible: status === Image.Ready
            }
            Text {   // initiale si pas de photo
                anchors.centerIn: parent
                visible: avatarImg.status !== Image.Ready
                text: root.curReal.length > 0 ? root.curReal.charAt(0).toUpperCase() : "N"
                color: "white"; font.pixelSize: 54
            }
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.curReal.length > 0 ? root.curReal : root.curName
            color: "white"; font.pixelSize: 24; font.weight: Font.DemiBold
        }
        // Sélecteur de compte : uniquement s'il y a plusieurs comptes réels
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 8
            visible: userModel.count > 1
            Repeater {
                model: userModel
                delegate: Rectangle {
                    width: 34; height: 34; radius: 17
                    color: index === root.userIdx ? root.accent : "#44ffffff"
                    Text { anchors.centerIn: parent; text: model.realName.length > 0 ? model.realName.charAt(0).toUpperCase() : "?"; color: "white"; font.pixelSize: 16 }
                    MouseArea { anchors.fill: parent; onClicked: { root.pickUser(index); password.forceActiveFocus() } }
                }
            }
        }
        Rectangle {
            width: parent.width; height: 46; radius: 23
            color: "#33ffffff"; border.color: password.activeFocus ? root.accent : "#44ffffff"; border.width: 1
            TextField {
                id: password
                anchors.fill: parent
                anchors.rightMargin: 46
                leftPadding: 18
                background: null
                color: "white"
                placeholderText: "Mot de passe  ·  Entrée pour continuer"
                placeholderTextColor: "#bbffffff"
                echoMode: TextInput.Password
                focus: true
                onTextChanged: if (text.length > 0) root.unlockStage = true
                onAccepted: sddm.login(root.curName, password.text, session.currentIndex)
            }
            Rectangle {
                width: 36; height: 36; radius: 18
                anchors.right: parent.right; anchors.rightMargin: 5; anchors.verticalCenter: parent.verticalCenter
                color: root.accent
                Text { anchors.centerIn: parent; text: "→"; color: "white"; font.pixelSize: 20 }
                MouseArea { anchors.fill: parent; onClicked: sddm.login(root.curName, password.text, session.currentIndex) }
            }
        }
        Text {
            id: message
            anchors.horizontalCenter: parent.horizontalCenter
            color: "#ff8fa8"; text: ""
        }
    }

    // Session (cachée : une seule session Novara) et boutons d'alimentation
    ComboBox { id: session; visible: false; model: sessionModel; textRole: "name"; currentIndex: sessionModel.lastIndex }

    Row {
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: 28
        spacing: 14
        Repeater {
            model: [
                { label: "Redémarrer", ok: sddm.canReboot, act: 0 },
                { label: "Éteindre", ok: sddm.canPowerOff, act: 1 }
            ]
            delegate: Rectangle {
                visible: modelData.ok
                width: lab.width + 28; height: 34; radius: 17
                color: "#33ffffff"
                Text { id: lab; anchors.centerIn: parent; text: modelData.label; color: "white"; font.pixelSize: 14 }
                MouseArea { anchors.fill: parent; onClicked: modelData.act === 0 ? sddm.reboot() : sddm.powerOff() }
            }
        }
    }
    Image {
        anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.margins: 28
        source: "file:///usr/share/novara/branding/novara-wordmark.svg"
        sourceSize.width: 170
        fillMode: Image.PreserveAspectFit
    }

    Keys.onPressed: { root.unlockStage = true; password.forceActiveFocus() }
    Component.onCompleted: { pickUser(userIdx); password.forceActiveFocus() }
}
