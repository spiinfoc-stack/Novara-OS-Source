#!/usr/bin/python3
"""Adapte LockScreenUi.qml (Plasma 5.27, Breeze) pour Novara. Usage : patch-lockscreen.py <fichier.qml> [--a11y] [--clock]
--a11y  : remplace le bouton « clavier visuel » par un menu Accessibilité (clavier visuel désactivé par défaut)
--clock : agrandit l'horloge (style Windows 11)
Retourne 0 si les motifs attendus ont été trouvés, 1 sinon (le fichier n'est alors pas modifié)."""
import sys

p = sys.argv[1]
flags = set(sys.argv[2:])
s = open(p, encoding="utf-8").read()
orig = s
ok = True
if "--a11y" in flags:
    old_vis = "visible: inputPanel.status == Loader.Ready"
    if old_vis in s and "id: footer" in s:
        s = s.replace(old_vis, "visible: false", 1)   # bouton « Virtual Keyboard » d'origine masqué
        panel = """
            Rectangle {
                id: novaraA11yPanel
                visible: false
                anchors.left: parent.left
                anchors.bottom: footer.top
                anchors.margins: PlasmaCore.Units.largeSpacing
                width: a11yRow.implicitWidth + PlasmaCore.Units.largeSpacing * 2
                height: a11yRow.implicitHeight + PlasmaCore.Units.largeSpacing
                radius: 10
                color: Qt.rgba(0.08, 0.04, 0.07, 0.92)
                border.color: Qt.rgba(1, 1, 1, 0.18)
                RowLayout {
                    id: a11yRow
                    anchors.centerIn: parent
                    PlasmaComponents3.ToolButton {
                        text: i18nd("plasma_lookandfeel_org.kde.lookandfeel", "Virtual Keyboard")
                        icon.name: inputPanel.keyboardActive ? "input-keyboard-virtual-on" : "input-keyboard-virtual-off"
                        enabled: inputPanel.status == Loader.Ready
                        onClicked: {
                            mainBlock.mainPasswordBox.forceActiveFocus();
                            inputPanel.showHide()
                        }
                    }
                }
            }

    """
        s = s.replace("        RowLayout {\n            id: footer", panel + "        RowLayout {\n            id: footer", 1)
        btn = """            PlasmaComponents3.ToolButton {
                    focusPolicy: Qt.TabFocus
                    Accessible.name: i18nd("plasma_lookandfeel_org.kde.lookandfeel", "Accessibility")
                    icon.name: "preferences-desktop-accessibility"
                    onClicked: novaraA11yPanel.visible = !novaraA11yPanel.visible
                }

                Battery {}"""
        s = s.replace("            Battery {}", btn, 1)
        open(p, "w", encoding="utf-8").write(s)
        print("verrouillage : menu Accessibilité ajouté")
    else:
        print("ATTENTION : structure du verrouillage inattendue, clavier visuel non remplacé", file=sys.stderr)
if "--clock" in flags:
    import re
    # `id: clock` en fin de ligne uniquement : « id: clockShadow » ne doit pas être touché (cela avait cassé le QML)
    s2, n = re.subn(r"(?m)^(\s*)id: clock\n(?=\s*property Item shadow)", r"\1id: clock\n\1scale: 1.15\n\1transformOrigin: Item.Center\n", s, count=1)
    if n:
        s = s2
    else:
        ok = False
if ok and s != orig:
    open(p, "w", encoding="utf-8").write(s)
sys.exit(0 if ok else 1)
