"""Test de fumée des interfaces Qt : crée chaque fenêtre hors écran et vérifie qu'aucune exception n'est levée.
Lancer : QT_QPA_PLATFORM=offscreen python3 tests/ui-smoke.py   (nécessite python3-pyqt5)
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", "/tmp/novara-ui-smoke-config")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "overlay", "usr", "lib", "python3", "dist-packages"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

from novara import ui  # noqa: E402

app = QApplication(sys.argv)
app.setStyleSheet(ui.STYLE)
failures = 0
for name, factory in (
    ("sysinfo", ui.SystemInfo),
    ("updater", ui.Updater),
    ("store", ui.Store),
    ("control-center", ui.ControlCenter),
    ("welcome", lambda: ui.Welcome(False)),
):
    try:
        w = factory()
        w.show()
        app.processEvents()
        w.close()
        print(f"OK    {name}")
    except Exception as exc:  # noqa: BLE001
        failures += 1
        print(f"ECHEC {name} : {exc!r}")
sys.exit(1 if failures else 0)
