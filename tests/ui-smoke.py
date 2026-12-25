"""Test de fumée des interfaces Qt : crée chaque fenêtre hors écran et vérifie qu'aucune exception n'est levée.
Lancer : QT_QPA_PLATFORM=offscreen python3 tests/ui-smoke.py   (nécessite python3-pyqt5)
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("XDG_CONFIG_HOME", "/tmp/novara-ui-smoke-config")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "overlay", "usr", "lib", "python3", "dist-packages"))

from PyQt5.QtWidgets import QApplication  # noqa: E402

from novara import shell_ui, ui  # noqa: E402

app = QApplication(sys.argv)
conf = ui.apply_look(app)
failures = 0
# Novara Update Publisher (édition Server) : fenêtre ouverte avec des dossiers temporaires, jamais les chemins du système
import functools  # noqa: E402
import tempfile  # noqa: E402
import novara  # noqa: E402
from novara import publisher_core  # noqa: E402

novara.__path__.append(os.path.join(os.path.dirname(__file__), "..", "server", "usr", "lib", "python3", "dist-packages", "novara"))
from novara import publisher_ui  # noqa: E402

_tmp = tempfile.mkdtemp()
publisher_core.History = functools.partial(publisher_core.History, os.path.join(_tmp, "srv"))
publisher_core.KeyStore = functools.partial(publisher_core.KeyStore, os.path.join(_tmp, "keys"))
for name, factory in (
    ("sysinfo", ui.SystemInfo),
    ("updater", ui.Updater),
    ("store", ui.Store),
    ("control-center", ui.ControlCenter),
    ("settings", ui.Settings),
    ("security", ui.Security),
    ("recovery", ui.Recovery),
    ("monitor", ui.Monitor),
    ("users", ui.UserManager),
    ("files", ui.FileManager),
    ("notifications", ui.NotificationsApp),
    ("devtools", ui.DevTools),
    ("debug", ui.DebugWindow),
    ("settings-hub", shell_ui.SettingsHub),
    ("settings-hub-about", lambda: shell_ui.SettingsHub("about")),
    ("start-menu", shell_ui.StartMenu),
    ("quick-settings", shell_ui.QuickSettings),
    ("publisher", publisher_ui.Publisher),
    ("toast-timed", lambda: ui.Toast("info", "Titre", "Texte", 1500)),
    ("welcome", lambda: ui.Welcome(False)),
    ("toast", lambda: ui.Toast("urgent", "Titre", "Texte")),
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
# Service D-Bus de notifications : l'objet doit s'instancier et enregistrer l'historique
try:
    from novara import notify_core
    svc = ui.NotificationService()
    nid = svc.Send("warning", "Test", "corps", "smoke")
    assert nid >= 1 and any(e["title"] == "Test" for e in notify_core.load_history())
    print("OK    NotificationService.Send")
except Exception as exc:  # noqa: BLE001
    failures += 1
    print(f"ECHEC NotificationService : {exc!r}")
# Changement de langue : la même fenêtre doit s'ouvrir en français
try:
    from novara import i18n
    i18n.set_language("fr", ["/tmp/novara-mo"])
    w = ui.Security()
    print("OK    langue fr :", i18n.current())
except Exception as exc:  # noqa: BLE001
    failures += 1
    print(f"ECHEC langue : {exc!r}")
sys.exit(1 if failures else 0)
