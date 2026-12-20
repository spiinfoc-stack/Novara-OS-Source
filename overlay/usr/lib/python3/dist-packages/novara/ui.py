"""Interfaces PyQt5 des applications Novara. Toute la logique est dans les modules *_core / controls / sysinfo."""

from __future__ import annotations

import os
import sys

from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtGui import QIcon
from PyQt5.QtWidgets import (
    QApplication, QComboBox, QCheckBox, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from . import controls, sysinfo, store_core, updater_core, __version__

STYLE = """
QWidget { background: #1e0914; color: #f5eef2; font-size: 14px; }
QPushButton { background: #341022; border: 1px solid #5a1a3a; border-radius: 10px; padding: 8px 14px; }
QPushButton:hover { background: #e0245e; }
QPushButton:disabled { color: #8a7480; background: #2a0e1c; }
QLineEdit, QPlainTextEdit, QListWidget, QComboBox { background: #160610; border: 1px solid #4a1630; border-radius: 8px; padding: 6px; }
QLabel#title { font-size: 22px; font-weight: 600; }
"""


class Worker(QThread):
    """Exécute une fonction bloquante hors du thread d'interface."""
    done = pyqtSignal(object)

    def __init__(self, fn, *args):
        super().__init__()
        self._fn, self._args = fn, args

    def run(self):
        try:
            self.done.emit(self._fn(*self._args))
        except Exception as exc:  # affichage à l'utilisateur, jamais d'échec silencieux
            self.done.emit(exc)


class Base(QWidget):
    def __init__(self, title: str):
        super().__init__()
        self.setWindowTitle(title)
        self.setWindowIcon(QIcon.fromTheme("novara-logo"))
        self.resize(640, 480)
        self.root = QVBoxLayout(self)
        head = QLabel(title)
        head.setObjectName("title")
        self.root.addWidget(head)
        self._workers: list[Worker] = []

    def background(self, fn, callback, *args):
        w = Worker(fn, *args)
        w.done.connect(callback)
        w.finished.connect(lambda: self._workers.remove(w) if w in self._workers else None)
        self._workers.append(w)
        w.start()

    def show_error(self, text: str):
        QMessageBox.warning(self, "Novara", text)


class SystemInfo(Base):
    def __init__(self):
        super().__init__("Informations système")
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.root.addWidget(self.text)
        btn = QPushButton("Actualiser")
        btn.clicked.connect(self.refresh)
        self.root.addWidget(btn)
        self.refresh()

    def refresh(self):
        self.text.setPlainText(sysinfo.format_report(sysinfo.collect()))


class Updater(Base):
    def __init__(self):
        super().__init__("Mises à jour")
        self.status = QLabel("Cliquez sur « Vérifier ».")
        self.list = QListWidget()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        row = QHBoxLayout()
        self.check_btn = QPushButton("Vérifier")
        self.apply_btn = QPushButton("Installer les mises à jour")
        self.apply_btn.setEnabled(False)
        row.addWidget(self.check_btn)
        row.addWidget(self.apply_btn)
        for w in (self.status, self.list, self.log):
            self.root.addWidget(w)
        self.root.addLayout(row)
        self.check_btn.clicked.connect(self.check)
        self.apply_btn.clicked.connect(self.apply)

    def check(self):
        self.status.setText("Actualisation des index (authentification requise)…")
        self.check_btn.setEnabled(False)
        self.background(updater_core.refresh_indexes, self._refreshed)

    def _refreshed(self, res):
        if isinstance(res, Exception) or not res.ok:
            self.log.appendPlainText(f"Erreur d'actualisation : {res if isinstance(res, Exception) else res.error}")
        self.status.setText("Lecture de la liste des mises à jour…")
        self.background(updater_core.check_updates, self._listed)

    def _listed(self, res):
        if isinstance(res, Exception):
            updates, err = [], str(res)
        else:
            updates, err = res
        self.list.clear()
        for u in updates:
            tag = " [sécurité]" if u.is_security else ""
            self.list.addItem(QListWidgetItem(f"{u.name}  {u.old_version} → {u.new_version}{tag}"))
        if err:
            self.status.setText(f"Erreur : {err}")
        else:
            self.status.setText(f"{len(updates)} mise(s) à jour disponible(s)." if updates else "Le système est à jour.")
        self.apply_btn.setEnabled(bool(updates))
        self.check_btn.setEnabled(True)

    def apply(self):
        if QMessageBox.question(self, "Novara", "Installer toutes les mises à jour listées ?") != QMessageBox.Yes:
            return
        self.apply_btn.setEnabled(False)
        self.status.setText("Installation en cours…")
        self.background(updater_core.apply_updates, self._applied)

    def _applied(self, res):
        if isinstance(res, Exception):
            self.status.setText(f"Erreur : {res}")
        elif res.ok:
            self.status.setText("Mises à jour installées.")
        else:
            self.status.setText("Échec de l'installation.")
            self.log.appendPlainText(res.error)


class Store(Base):
    def __init__(self):
        super().__init__("Logithèque Novara")
        self.results: list[store_core.Package] = []
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText("Rechercher une application…")
        self.list = QListWidget()
        self.info = QLabel("")
        row = QHBoxLayout()
        self.install_btn = QPushButton("Installer")
        self.remove_btn = QPushButton("Désinstaller")
        row.addWidget(self.install_btn)
        row.addWidget(self.remove_btn)
        for w in (self.search_box, self.list, self.info):
            self.root.addWidget(w)
        self.root.addLayout(row)
        self.search_box.returnPressed.connect(self.search)
        self.install_btn.clicked.connect(lambda: self.act(store_core.install, "Installer"))
        self.remove_btn.clicked.connect(lambda: self.act(store_core.remove, "Désinstaller"))

    def search(self):
        self.info.setText("Recherche…")
        self.background(store_core.search, self._found, self.search_box.text())

    def _found(self, res):
        if isinstance(res, Exception):
            self.info.setText(f"Erreur : {res}")
            return
        self.results, warnings = res
        self.list.clear()
        for p in self.results:
            self.list.addItem(f"{p.name} — {p.description}   [source : {p.source}]")
        self.info.setText("  ".join(warnings) if warnings else f"{len(self.results)} résultat(s)")

    def act(self, fn, label):
        i = self.list.currentRow()
        if i < 0:
            return
        pkg = self.results[i]
        if QMessageBox.question(self, "Novara", f"{label} « {pkg.name} » depuis {pkg.source} ?") != QMessageBox.Yes:
            return
        self.info.setText(f"{label} {pkg.name}…")
        self.background(fn, self._acted, pkg)

    def _acted(self, res):
        if isinstance(res, Exception):
            self.info.setText(f"Erreur : {res}")
        else:
            self.info.setText("Terminé." if res.ok else f"Échec : {res.error}")


class ControlCenter(Base):
    GROUPS = [
        ("Réseau", [("Wi-Fi activé", "wifi_on"), ("Wi-Fi désactivé", "wifi_off"), ("Réglages réseau…", "open_network")]),
        ("Bluetooth", [("Activer", "bluetooth_on"), ("Désactiver", "bluetooth_off"), ("Réglages…", "open_bluetooth")]),
        ("Son", [("Volume +", "volume_up"), ("Volume −", "volume_down"), ("Muet", "volume_mute"), ("Réglages…", "open_audio")]),
        ("Écran", [("Luminosité +", "brightness_up"), ("Luminosité −", "brightness_down"), ("Réglages…", "open_display")]),
        ("Apparence", [("Thème Novara", "theme_novara"), ("Réglages du thème…", "open_theme"), ("Notifications…", "open_notifications")]),
        ("Alimentation", [("Énergie…", "open_power"), ("Fermer la session", "logout"), ("Redémarrer", "reboot"), ("Éteindre", "poweroff")]),
    ]
    CONFIRM = {"reboot", "poweroff", "logout"}

    def __init__(self):
        super().__init__("Centre de contrôle Novara")
        self.status = QLabel("")
        grid = QGridLayout()
        for r, (group, items) in enumerate(self.GROUPS):
            grid.addWidget(QLabel(f"<b>{group}</b>"), r, 0)
            for c, (label, action) in enumerate(items, start=1):
                b = QPushButton(label)
                b.setEnabled(controls.available(action))
                if not b.isEnabled():
                    b.setToolTip("Outil système absent")
                b.clicked.connect(lambda _=False, a=action: self.do(a))
                grid.addWidget(b, r, c)
        self.root.addLayout(grid)
        dock = QHBoxLayout()
        conf = controls.read_dock_conf()
        self.pos = QComboBox()
        self.pos.addItems(controls.DOCK_POSITIONS)
        self.pos.setCurrentText(conf["location"])
        self.hide_cb = QCheckBox("Masquer automatiquement")
        self.hide_cb.setChecked(conf["hiding"] == "autohide")
        save = QPushButton("Enregistrer le dock")
        save.clicked.connect(self.save_dock)
        for w in (QLabel("<b>Dock</b>"), self.pos, self.hide_cb, save):
            dock.addWidget(w)
        self.root.addLayout(dock)
        self.root.addWidget(self.status)

    def do(self, action: str):
        if action in self.CONFIRM and QMessageBox.question(self, "Novara", "Confirmer cette action ?") != QMessageBox.Yes:
            return
        self.status.setText("…")
        self.background(controls.run_action, self._done)

    def _done(self, res):
        self.status.setText("" if not isinstance(res, Exception) and res.ok else f"Erreur : {res if isinstance(res, Exception) else res.error}")

    def save_dock(self):
        res = controls.write_dock_conf(self.pos.currentText(), "autohide" if self.hide_cb.isChecked() else "none")
        self.status.setText(res.stdout if res.ok else f"Erreur : {res.error}")


class Welcome(Base):
    def __init__(self, first_run: bool):
        super().__init__("Bienvenue dans Novara OS")
        self.first_run = first_run
        info = sysinfo.collect()
        self.root.addWidget(QLabel(f"Novara OS {__version__} — {info['kernel']}"))
        self.root.addWidget(QLabel("Votre système est prêt. Quelques raccourcis utiles :"))
        for label, cmd in (("Centre de contrôle", "novara-control-center"), ("Mises à jour", "novara-updater"),
                           ("Logithèque", "novara-store"), ("Informations système", "novara-sysinfo")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cmd: os.spawnvp(os.P_NOWAIT, c, [c]))
            self.root.addWidget(b)
        self.never = QCheckBox("Ne plus afficher au démarrage")
        self.never.setChecked(first_run)
        self.root.addWidget(self.never)

    def closeEvent(self, e):
        if self.never.isChecked():
            flag_dir = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "novara")
            os.makedirs(flag_dir, exist_ok=True)
            open(os.path.join(flag_dir, "welcome-done"), "w").close()
        super().closeEvent(e)


def main(app_name: str, argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    if app_name == "welcome" and "--first-run" in argv:
        flag = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"), "novara", "welcome-done")
        if os.path.exists(flag):
            return 0
    app = QApplication(argv)
    app.setStyleSheet(STYLE)
    windows = {
        "sysinfo": SystemInfo, "updater": Updater, "store": Store, "control-center": ControlCenter,
        "welcome": lambda: Welcome("--first-run" in argv),
    }
    win = windows[app_name]()
    win.show()
    return app.exec_()
