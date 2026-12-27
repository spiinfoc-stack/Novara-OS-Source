"""Interfaces PyQt5 des applications Novara. Toute la logique est dans les modules *_core / controls / sysinfo / themes.

Chaque texte visible passe par `_()` (gettext, français/anglais). Les actions longues s'exécutent hors du thread d'interface.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import signal
import sys
import time

from PyQt5.QtCore import QEasingCurve, QObject, QPoint, QRectF, QPropertyAnimation, Qt, QThread, QTimer, Q_CLASSINFO, pyqtSignal, pyqtSlot
from PyQt5.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QComboBox, QFileDialog, QGridLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSlider, QTableWidget,
    QTableWidgetItem, QTabWidget, QSpinBox, QVBoxLayout, QWidget, QDialog, QFormLayout, QDialogButtonBox,
)

from . import (vicons, accounts_core, ota_core, admin_core, debug_core, hwdetect, taskbar, tint,
               admin_core, controls, files_core, monitor_core, notify_core, recovery_core, security_core, settings,
               store_core, sysinfo, themes, updater_core, users_core, __version__)
from .i18n import _, set_language

THEME_LABELS = {
    "burgundy": "Burgundy", "red": "Red", "orange": "Orange", "purple": "Purple", "blue": "Blue",
    "green": "Green", "light": "Light", "dark": "Dark", "glass": "Liquid Glass",
}
PROFILE_NAMES = {"balanced": "Balanced", "performance": "Performance", "economy": "Power saving"}
LEVEL_LABELS = {"urgent": "Urgent", "warning": "Warning", "critical": "Critical error", "success": "Success", "normal": "Normal", "info": "Information"}


def apply_look(app: QApplication) -> dict:
    """Charge les réglages (langue, thème, transparence) et les applique à l'application."""
    conf = settings.load()
    set_language(conf["language"])
    app.setStyleSheet(themes.stylesheet(conf["theme"], conf["transparency"], conf["animations"]))
    return conf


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


def res_error(res) -> str:
    return str(res) if isinstance(res, Exception) else res.error


def res_ok(res) -> bool:
    return not isinstance(res, Exception) and res.ok


class Base(QWidget):
    def __init__(self, title: str, size=(720, 520)):
        super().__init__()
        conf = settings.load()
        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground, True)
        if conf["transparency"] < 100:
            self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setWindowTitle(title)
        self.setWindowIcon(QIcon.fromTheme("novara-logo"))
        self.resize(*size)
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

    def confirm(self, text: str) -> bool:
        return QMessageBox.question(self, "Novara", text) == QMessageBox.Yes


def notify(level: str, title: str, body: str = "", app: str = "novara"):
    """Envoie une notification Novara sans jamais bloquer ni échouer bruyamment."""
    try:
        notify_core.send(level, title, body, app)
    except Exception:
        pass


# ---------------------------------------------------------------- Informations système
class SystemInfo(Base):
    def __init__(self):
        super().__init__(_("System Information"))
        self.text = QPlainTextEdit()
        self.text.setReadOnly(True)
        self.root.addWidget(self.text)
        about = QLabel(_("Novara OS Belgrade — developed by Novara Développement Team."))
        about.setObjectName("muted")
        about.setWordWrap(True)
        self.root.addWidget(about)
        btn = QPushButton(_("Refresh"))
        btn.clicked.connect(self.refresh)
        lic = QPushButton(_("Open-source licences"))
        lic.clicked.connect(lambda: QMessageBox.information(self, "Novara", _("Novara OS includes free software released under the GNU GPL, LGPL and other licences. The licence texts are in /usr/share/doc and /usr/share/common-licenses, and the full notice is in /usr/share/doc/novara-legal/NOTICE.")))
        self.root.addWidget(btn)
        self.root.addWidget(lic)
        self.refresh()

    def refresh(self):
        self.text.setPlainText(sysinfo.format_report(sysinfo.collect()))


# ---------------------------------------------------------------- Mises à jour
def _ota_run(bundle: bytes):
    """Envoie le lot téléchargé au helper root (il revérifie tout : signature, sommes, chemins)."""
    return admin_core.helper("ota-apply", stdin=bundle)


class Updater(Base):
    def __init__(self):
        super().__init__(_("Updates"))
        self.status = QLabel(_("Click “Check”."))
        self.list = QListWidget()
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        self.auto = QLabel("")
        self.auto.setObjectName("muted")
        row = QHBoxLayout()
        self.check_btn = QPushButton(_("Check"))
        self.apply_btn = QPushButton(_("Install updates"))
        self.apply_btn.setEnabled(False)
        row.addWidget(self.check_btn)
        row.addWidget(self.apply_btn)
        for w in (self.status, self.auto, self.list, self.log):
            self.root.addWidget(w)
        self.root.addLayout(row)
        # --- Novara Update : mises à jour de Novara lui-même, sans réinstallation
        self.ota_label = QLabel("")
        self.ota_label.setWordWrap(True)
        self.ota_found = None
        crow = QHBoxLayout()
        crow.addWidget(QLabel(_("Update channel:")))
        self.ota_channel = QComboBox()
        for c, label in (("beta", _("Beta (testers)")), ("stable", _("Stable (validated)")), ("security", _("Security fixes only"))):
            self.ota_channel.addItem(label, c)
        self.ota_channel.setCurrentIndex(max(0, self.ota_channel.findData(settings.load()["update_channel"])))
        self.ota_channel.currentIndexChanged.connect(self.ota_set_channel)
        crow.addWidget(self.ota_channel, 1)
        self.ota_hist_btn = QPushButton(_("Update history"))
        self.ota_hist_btn.clicked.connect(self.ota_show_history)
        crow.addWidget(self.ota_hist_btn)
        self.ota_notes = QPlainTextEdit()
        self.ota_notes.setReadOnly(True)
        self.ota_notes.setMaximumHeight(110)
        self.ota_notes.setPlaceholderText(_("Release notes appear here once an update is found."))
        orow = QHBoxLayout()
        self.ota_check = QPushButton(_("Check for a Novara update"))
        self.ota_install = QPushButton(_("Install the Novara update"))
        self.ota_install.setEnabled(False)
        self.ota_undo = QPushButton(_("Undo the last Novara update"))
        for w in (self.ota_check, self.ota_install, self.ota_undo):
            orow.addWidget(w)
        self.root.addWidget(self.ota_label)
        self.root.addLayout(crow)
        self.root.addWidget(self.ota_notes)
        self.root.addLayout(orow)
        self.ota_check.clicked.connect(self.ota_do_check)
        self.ota_install.clicked.connect(self.ota_do_install)
        self.ota_undo.clicked.connect(self.ota_do_undo)
        self.ota_show_local()
        self.check_btn.clicked.connect(self.check)
        self.apply_btn.clicked.connect(self.apply)
        on = security_core.auto_updates_enabled(security_core.read_file("/etc/apt/apt.conf.d/20auto-upgrades"))
        self.auto.setText(_("Automatic security updates: on") if on else _("Automatic security updates: off"))

    def ota_show_local(self, extra: str = ""):
        info = ota_core.local_info()
        self.ota_label.setText(_("Novara system: build {b} ({d}), channel {c}.").format(b=info.get("build", 0), d=(info.get("date") or "?")[:10], c=settings.load()["update_channel"]) + (" " + extra if extra else ""))

    def ota_set_channel(self):
        conf = settings.load()
        conf["update_channel"] = self.ota_channel.currentData()
        settings.save(conf)
        self.ota_found = None
        self.ota_install.setEnabled(False)
        self.ota_notes.clear()
        self.ota_show_local()

    def ota_show_history(self):
        rows = ota_core.read_history()
        if not rows:
            return QMessageBox.information(self, "Novara", _("No Novara update installed yet."))
        QMessageBox.information(self, "Novara", "\n".join(
            _("Build {b} ({v}) · channel {c} · {d}").format(b=r.get("build", "?"), v=r.get("version") or "—", c=r.get("channel", "beta"), d=r.get("date", "")) for r in reversed(rows)))

    def ota_do_check(self):
        self.ota_check.setEnabled(False)
        self.ota_label.setText(_("Looking for a Novara update…"))
        self.background(lambda: ota_core.check(settings.load()["update_channel"]), self._ota_checked)

    def _ota_checked(self, res):
        self.ota_check.setEnabled(True)
        if isinstance(res, Exception):
            return self.ota_show_local(_("Check failed: {err}").format(err=res))
        self.ota_found = res
        if res is None:
            self.ota_install.setEnabled(False)
            return self.ota_show_local(_("Novara is up to date."))
        self.ota_install.setEnabled(True)
        self.ota_notes.setPlainText(((_("SECURITY UPDATE") + "\n\n") if res.get("security") else "") + (res.get("notes") or ""))
        self.ota_show_local(_("Build {b} is available ({t}).").format(b=res["build"], t=res["tag"]))

    def ota_do_install(self):
        if not self.ota_found or not self.confirm(_("Download and install Novara build {b}? The update is verified (signature) and can be undone.").format(b=self.ota_found["build"])):
            return
        found = self.ota_found
        self.ota_install.setEnabled(False)
        self.ota_label.setText(_("Downloading and verifying…"))

        def work():
            bundle = ota_core.download_bundle(found)
            return _ota_run(bundle)
        self.background(work, self._ota_installed)

    def _ota_installed(self, res):
        if isinstance(res, Exception) or not res.ok:
            self.ota_show_local(_("Update refused or failed: {err}").format(err=res if isinstance(res, Exception) else res.error))
            notify("urgent", _("Novara update failed"), str(res)[:200], "updater")
            return
        self.ota_found = None
        self.ota_show_local(_("Update installed. Close and reopen the Novara applications, or log out and back in, to use the new version."))
        notify("success", _("Novara updated"), _("Log out and back in to finish."), "updater")

    def ota_do_undo(self):
        if not self.confirm(_("Undo the last Novara update?")):
            return
        self.background(lambda: admin_core.helper("ota-rollback"), lambda r: self.ota_show_local(_("Previous version restored.") if res_ok(r) else _("Undo failed: {err}").format(err=res_error(r))))

    def check(self):
        self.status.setText(_("Refreshing package indexes (authentication required)…"))
        self.check_btn.setEnabled(False)
        self.background(updater_core.refresh_indexes, self._refreshed)

    def _refreshed(self, res):
        if not res_ok(res):
            self.log.appendPlainText(_("Refresh error: {err}").format(err=res_error(res)))
        self.status.setText(_("Reading the list of updates…"))
        self.background(updater_core.check_updates, self._listed)

    def _listed(self, res):
        updates, err = ([], str(res)) if isinstance(res, Exception) else res
        self.list.clear()
        for u in updates:
            tag = " [" + _("security") + "]" if u.is_security else ""
            self.list.addItem(QListWidgetItem(f"{u.name}  {u.old_version} → {u.new_version}{tag}"))
        if err:
            self.status.setText(_("Error: {err}").format(err=err))
        else:
            n_sec = sum(1 for u in updates if u.is_security)
            self.status.setText(_("{n} update(s) available ({s} security).").format(n=len(updates), s=n_sec) if updates else _("The system is up to date."))
            if updates:
                notify("warning" if n_sec else "info", _("Updates available"), _("{n} update(s), {s} security").format(n=len(updates), s=n_sec), "updater")
        self.apply_btn.setEnabled(bool(updates))
        self.check_btn.setEnabled(True)

    def apply(self):
        if not self.confirm(_("Install all listed updates?")):
            return
        self.apply_btn.setEnabled(False)
        self.status.setText(_("Installing…"))
        self.background(updater_core.apply_updates, self._applied)

    def _applied(self, res):
        if res_ok(res):
            self.status.setText(_("Updates installed."))
            notify("normal", _("Updates installed"), "", "updater")
        else:
            self.status.setText(_("Installation failed."))
            self.log.appendPlainText(res_error(res))
            notify("urgent", _("Update installation failed"), res_error(res)[:200], "updater")


# ---------------------------------------------------------------- Logithèque
class Store(Base):
    def __init__(self):
        super().__init__(_("Novara Store"))
        self.results: list[store_core.Package] = []
        self.search_box = QLineEdit()
        self.search_box.setPlaceholderText(_("Search for an application…"))
        self.list = QListWidget()
        self.info = QLabel("")
        row = QHBoxLayout()
        self.install_btn = QPushButton(_("Install"))
        self.remove_btn = QPushButton(_("Uninstall"))
        row.addWidget(self.install_btn)
        row.addWidget(self.remove_btn)
        for w in (self.search_box, self.list, self.info):
            self.root.addWidget(w)
        self.root.addLayout(row)
        self.search_box.returnPressed.connect(self.search)
        self.install_btn.clicked.connect(lambda: self.act(store_core.install, _("Install")))
        self.remove_btn.clicked.connect(lambda: self.act(store_core.remove, _("Uninstall")))

    def search(self):
        self.info.setText(_("Searching…"))
        self.background(store_core.search, self._found, self.search_box.text())

    def _found(self, res):
        if isinstance(res, Exception):
            self.info.setText(_("Error: {err}").format(err=res))
            return
        self.results, warnings = res
        self.list.clear()
        for p in self.results:
            self.list.addItem(f"{p.name} — {p.description}   [{_('source')}: {p.source}]")
        self.info.setText("  ".join(warnings) if warnings else _("{n} result(s)").format(n=len(self.results)))

    def act(self, fn, label):
        i = self.list.currentRow()
        if i < 0:
            return
        pkg = self.results[i]
        if not self.confirm(_("{action} “{name}” from {source}?").format(action=label, name=pkg.name, source=pkg.source)):
            return
        self.info.setText(f"{label} {pkg.name}…")
        self.background(fn, self._acted, pkg)

    def _acted(self, res):
        self.info.setText(_("Done.") if res_ok(res) else _("Failed: {err}").format(err=res_error(res)))


# ---------------------------------------------------------------- Réglages (moteur de thèmes, langue, profils)
class Settings(Base):
    def __init__(self):
        super().__init__(_("Novara Settings"), (640, 560))
        self.conf = settings.load()
        tabs = QTabWidget()
        self.tabs = tabs
        self.root.addWidget(tabs)

        look = QWidget()
        lf = QFormLayout(look)
        self.theme = QComboBox()
        for key in settings.THEMES:
            self.theme.addItem(_(THEME_LABELS[key]), key)
        self.theme.setCurrentIndex(settings.THEMES.index(self.conf["theme"]))
        self.transp = QSlider(Qt.Horizontal)
        self.transp.setRange(30, 100)
        self.transp.setValue(self.conf["transparency"])
        self.anim = QCheckBox(_("Smooth animations"))
        self.anim.setChecked(self.conf["animations"])
        self.blur = QCheckBox(_("Light background blur"))
        self.blur.setChecked(self.conf["blur"])
        lf.addRow(_("Theme"), self.theme)
        lf.addRow(_("Window opacity"), self.transp)
        lf.addRow(self.anim)
        lf.addRow(self.blur)
        tabs.addTab(look, _("Appearance"))

        perf = QWidget()
        pf = QFormLayout(perf)
        self.profile = QComboBox()
        self.profile.addItem(_("Balanced"), "balanced")
        self.profile.addItem(_("Performance (no animations or blur)"), "performance")
        self.profile.addItem(_("Power saving (minimal effects, power-saver mode)"), "economy")
        self.profile.setCurrentIndex(settings.PROFILES.index(self.conf["profile"]))
        pf.addRow(_("Profile"), self.profile)
        self.auto_profile = QCheckBox(_("Choose the profile automatically from this computer's hardware"))
        self.auto_profile.setChecked(self.conf["auto_profile"])
        pf.addRow(self.auto_profile)
        self.detect_btn = QPushButton(_("Detect hardware"))
        self.detect_lbl = QLabel("")
        self.detect_lbl.setWordWrap(True)
        self.detect_btn.clicked.connect(self.detect_hw)
        pf.addRow(self.detect_btn, self.detect_lbl)
        hint = QLabel(_("The Performance profile disables animations and blur to save memory and CPU on older computers."))
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        pf.addRow(hint)
        tabs.addTab(perf, _("Performance"))

        lang = QWidget()
        gf = QFormLayout(lang)
        self.lang = QComboBox()
        self.lang.addItem(_("Automatic (system language)"), "auto")
        self.lang.addItem("Français", "fr")
        self.lang.addItem("English", "en")
        self.lang.setCurrentIndex(settings.LANGUAGES.index(self.conf["language"]))
        gf.addRow(_("Language of Novara applications"), self.lang)
        tabs.addTab(lang, _("Language"))

        bar = QWidget()
        bf = QFormLayout(bar)
        tb = self.conf["taskbar"]
        self.tb_layout = QComboBox()
        self.tb_layout.addItem(_("Spread across the width"), "spread")
        self.tb_layout.addItem(_("Grouped in the centre"), "center")
        self.tb_layout.addItem(_("One floating bar"), "single")
        self.tb_layout.addItem(_("Straight bar (ChromeOS style)"), "bar")
        self.tb_layout.setCurrentIndex(settings.TASKBAR_LAYOUT.index(tb["layout"]))
        self.tb_pos = QComboBox()
        self.tb_pos.addItem(_("Bottom"), "bottom")
        self.tb_pos.addItem(_("Top"), "top")
        self.tb_pos.setCurrentIndex(settings.TASKBAR_POSITION.index(tb["position"]))
        self.tb_slots = QSpinBox()
        self.tb_slots.setRange(3, 14)
        self.tb_slots.setValue(tb["slots"])
        self.tb_search = QCheckBox(_("Show the Search label"))
        self.tb_search.setChecked(tb["search_label"])
        self.tb_date = QCheckBox(_("Show the date next to the time"))
        self.tb_date.setChecked(tb["show_date"])
        self.tb_hide = QCheckBox(_("Hide automatically"))
        self.tb_hide.setChecked(tb["hiding"] == "autohide")
        self.tb_height = QSlider(Qt.Horizontal)
        self.tb_height.setRange(36, 64)
        self.tb_height.setValue(tb["height"])
        self.tb_opacity = QComboBox()
        for key, label in (("adaptive", "Adaptive"), ("translucent", "Translucent"), ("opaque", "Opaque")):
            self.tb_opacity.addItem(_(label), key)
        self.tb_opacity.setCurrentIndex(settings.TASKBAR_OPACITY.index(tb["opacity"]))
        self.tint = QCheckBox(_("Liquid Glass theme: adapt colours to the wallpaper"))
        self.tint.setChecked(self.conf["adaptive_tint"])
        self.pinned = QListWidget()
        for d in tb["pinned"]:
            self.pinned.addItem(d)
        pin_row = QHBoxLayout()
        pin_add, pin_del = QPushButton(_("Pin an application…")), QPushButton(_("Unpin"))
        pin_row.addWidget(pin_add)
        pin_row.addWidget(pin_del)
        pin_add.clicked.connect(self.pin_app)
        pin_del.clicked.connect(lambda: self.pinned.takeItem(self.pinned.currentRow()))
        bf.addRow(_("Capsule layout"), self.tb_layout)
        bf.addRow(_("Position"), self.tb_pos)
        bf.addRow(_("Application slots"), self.tb_slots)
        bf.addRow(self.tb_search)
        bf.addRow(self.tb_date)
        bf.addRow(self.tb_hide)
        bf.addRow(_("Size"), self.tb_height)
        bf.addRow(_("Transparency"), self.tb_opacity)
        bf.addRow(self.tint)
        bf.addRow(_("Pinned applications"), self.pinned)
        bf.addRow(pin_row)
        tabs.addTab(bar, _("Taskbar"))

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.apply_btn = QPushButton(_("Apply"))
        self.apply_btn.clicked.connect(self.apply)
        self.root.addWidget(self.status)
        self.root.addWidget(self.apply_btn)

    def detect_hw(self):
        self.detect_lbl.setText(_("Detecting…"))
        self.background(hwdetect.detect, self._detected)

    def _detected(self, rec):
        if isinstance(rec, Exception):
            return self.detect_lbl.setText(_("Error: {err}").format(err=rec))
        self.detect_lbl.setText(_("{mem} MiB RAM, {cores} core(s), hardware graphics: {gpu}. Recommended profile: {p}.").format(
            mem=rec["mem_mb"], cores=rec["cores"], gpu=_("no") if rec["software_gpu"] else _("yes"), p=rec["profile"]))
        i = settings.PROFILES.index(rec["profile"])
        self.profile.setCurrentIndex(i)

    def pin_app(self):
        apps = [a for a in taskbar.installed_apps() if a not in [self.pinned.item(i).text() for i in range(self.pinned.count())]]
        item, ok = QInputDialog.getItem(self, "Novara", _("Application to pin:"), apps, 0, False)
        if ok and item:
            self.pinned.addItem(item)

    def collect(self) -> dict:
        out = dict(self.conf)      # conserve les réglages que cette page ne modifie pas (son des notifications, anti-spam, canal de mises à jour…)
        out.update({"theme": self.theme.currentData(), "transparency": self.transp.value(), "animations": self.anim.isChecked(),
                    "blur": self.blur.isChecked(), "profile": self.profile.currentData(), "language": self.lang.currentData(),
                    "auto_profile": self.auto_profile.isChecked(), "adaptive_tint": self.tint.isChecked(),
                    "taskbar": {"align": self.conf["taskbar"]["align"], "hiding": "autohide" if self.tb_hide.isChecked() else "none",
                                "height": self.tb_height.value(), "opacity": self.tb_opacity.currentData(),
                                "layout": self.tb_layout.currentData(), "position": self.tb_pos.currentData(), "slots": self.tb_slots.value(),
                                "search_label": self.tb_search.isChecked(), "show_date": self.tb_date.isChecked(),
                                "pinned": [self.pinned.item(i).text() for i in range(self.pinned.count())]}})
        return out

    def apply(self):
        self.conf = settings.save(self.collect())
        set_language(self.conf["language"])
        app = QApplication.instance()
        app.setStyleSheet(themes.stylesheet(self.conf["theme"], self.conf["transparency"], self.conf["animations"]))
        self.status.setText(_("Applying…"))
        self.apply_btn.setEnabled(False)
        self.background(self._do_apply, self._applied, self.conf)

    @staticmethod
    def _do_apply(conf):
        res = themes.apply_theme(conf["theme"]) + themes.apply_profile(conf["profile"], conf["animations"], conf["blur"])
        if conf["adaptive_tint"] and conf["theme"] == "glass":
            res += tint.apply_from_wallpaper(themes.wallpaper_path(conf["theme"]))
        res.append(taskbar.apply(conf["taskbar"]))
        return [r for r in res if not r.ok]

    def _applied(self, failures):
        self.apply_btn.setEnabled(True)
        if isinstance(failures, Exception):
            self.status.setText(_("Error: {err}").format(err=failures))
        elif failures:
            self.status.setText(_("Saved. Some desktop settings could not be applied: {err}").format(err=failures[0].error))
        else:
            self.status.setText(_("Settings saved and applied. Reopen Novara applications to change their language."))
            notify("info", _("Settings applied"), _(THEME_LABELS[self.conf["theme"]]), "settings")



# ---------------------------------------------------------------- Novara Debug
class DebugWindow(Base):
    """Diagnostic et tests de Novara OS, protégé par un code d'accès (voir debug_core). Mode lecture seule par défaut."""

    def __init__(self):
        super().__init__(_("Novara Debug"), (860, 620))
        self.unlocked = False
        self.gate = QWidget()
        gl = QVBoxLayout(self.gate)
        self.gate_msg = QLabel("")
        self.gate_msg.setWordWrap(True)
        self.pin = QLineEdit()
        self.pin.setEchoMode(QLineEdit.Password)
        self.pin2 = QLineEdit()
        self.pin2.setEchoMode(QLineEdit.Password)
        self.pin2.setPlaceholderText(_("Confirm the code"))
        self.go = QPushButton("")
        self.go.clicked.connect(self.gate_action)
        self.pin.returnPressed.connect(self.gate_action)
        for w in (self.gate_msg, self.pin, self.pin2, self.go):
            gl.addWidget(w)
        gl.addStretch(1)
        self.root.addWidget(self.gate)
        self.tabs = QTabWidget()
        self.tabs.setVisible(False)
        self.root.addWidget(self.tabs)
        self.build_tabs()
        self.refresh_gate()

    # --- code d'accès
    def refresh_gate(self):
        if debug_core.is_set() or os.path.exists(debug_core.PIN_FILE):
            self.mode = "verify"
            self.gate_msg.setText(_("Enter the access code to use Novara Debug."))
            self.pin2.setVisible(False)
            self.go.setText(_("Unlock"))
        else:
            self.mode = "set"
            self.gate_msg.setText(_("No access code is defined yet. Choose one (6 digits or more): an administrator authentication is required to save it."))
            self.pin2.setVisible(True)
            self.go.setText(_("Set the code…"))
        self.pin.setPlaceholderText(_("Access code"))
        self.pin.clear(); self.pin2.clear()
        self.pin.setFocus()

    def gate_action(self):
        pin = self.pin.text()
        if self.mode == "set":
            if not debug_core.valid_pin(pin):
                return self.show_error(_("The code must contain at least 6 digits."))
            if pin != self.pin2.text():
                return self.show_error(_("The codes do not match."))
            self.go.setEnabled(False)
            self.background(lambda: admin_core.helper("debug-pin-set", stdin=pin + "\n"), self._pin_set)
        else:
            self.go.setEnabled(False)
            self.background(lambda: admin_core.helper_raw("/usr/libexec/novara-debug-verify", stdin=pin + "\n"), self._pin_checked)

    def _pin_set(self, res):
        self.go.setEnabled(True)
        if isinstance(res, Exception) or not res.ok:
            return self.show_error(_("Could not save the code: {err}").format(err=res if isinstance(res, Exception) else res.error))
        debug_core.log_action("pin-set")
        self.refresh_gate()

    def _pin_checked(self, res):
        self.go.setEnabled(True)
        code = getattr(res, "returncode", 1)
        if code == 0:
            self.unlocked = True
            debug_core.log_action("unlock")
            self.gate.setVisible(False)
            self.tabs.setVisible(True)
            return
        debug_core.log_action("unlock-failed", f"code {code}")
        self.pin.clear()
        self.show_error({3: _("Too many attempts. Try again later."), 4: _("No access code is defined.")}.get(code, _("Incorrect code.")))

    # --- onglets
    def build_tabs(self):
        t = self.tabs
        # Notifications
        nt = QWidget(); nf = QFormLayout(nt)
        self.n_level = QComboBox()
        for lv in settings.LEVELS:
            self.n_level.addItem(_(LEVEL_LABELS[lv]), lv)
        self.n_title = QLineEdit(_("Test notification"))
        self.n_body = QLineEdit(_("This is a test message."))
        self.n_dur = QSpinBox()
        self.n_dur.setRange(0, 600)
        self.n_dur.setValue(6)
        self.n_dur.setSuffix(" s")
        self.n_dur.setSpecialValueText(_("until closed"))
        send = QPushButton(_("Send now"))
        send.clicked.connect(self.send_test)
        allb = QPushButton(_("Send one of each level"))
        allb.clicked.connect(self.send_all)
        for lab, w in ((_("Level"), self.n_level), (_("Title"), self.n_title), (_("Message"), self.n_body), (_("Duration"), self.n_dur)):
            nf.addRow(lab, w)
        nf.addRow(send); nf.addRow(allb)
        t.addTab(nt, _("Notifications"))
        # Journaux
        self.logs = QPlainTextEdit(); self.logs.setReadOnly(True)
        lw = QWidget(); ll = QVBoxLayout(lw)
        self.log_prio = QComboBox()
        for p in ("err", "warning", "notice", "info"):
            self.log_prio.addItem(p, p)
        self.log_prio.setCurrentIndex(1)
        lb = QPushButton(_("Refresh"))
        lb.clicked.connect(self.load_logs)
        ll.addWidget(self.log_prio); ll.addWidget(lb); ll.addWidget(self.logs)
        t.addTab(lw, _("Logs"))
        # Services et processus
        self.svc = QPlainTextEdit(); self.svc.setReadOnly(True)
        sw = QWidget(); sl = QVBoxLayout(sw)
        sb = QPushButton(_("Refresh"))
        sb.clicked.connect(self.load_services)
        sl.addWidget(sb); sl.addWidget(self.svc)
        t.addTab(sw, _("Services and processes"))
        # Ressources
        self.res = QPlainTextEdit(); self.res.setReadOnly(True)
        rw = QWidget(); rl = QVBoxLayout(rw)
        rb = QPushButton(_("Measure"))
        rb.clicked.connect(self.load_resources)
        rl.addWidget(rb); rl.addWidget(self.res)
        t.addTab(rw, _("Resources"))
        # Réseau et matériel
        self.net = QPlainTextEdit(); self.net.setReadOnly(True)
        nw = QWidget(); nl = QVBoxLayout(nw)
        b1 = QPushButton(_("Network test"))
        b1.clicked.connect(self.load_network)
        b2 = QPushButton(_("Hardware information"))
        b2.clicked.connect(self.load_hardware)
        nl.addWidget(b1); nl.addWidget(b2); nl.addWidget(self.net)
        t.addTab(nw, _("Network and hardware"))
        # Composants Novara
        cw = QWidget(); cl = QVBoxLayout(cw)
        self.comp = QPlainTextEdit(); self.comp.setReadOnly(True)
        row = QHBoxLayout()
        for label, fn in ((_("Open Novara applications"), self.open_apps), (_("Lock screen test"), self.lock_test),
                          (_("Taskbar status"), self.taskbar_status), (_("Accounts and photos"), self.accounts_status)):
            b = QPushButton(label); b.clicked.connect(fn); row.addWidget(b)
        cl.addLayout(row); cl.addWidget(self.comp)
        t.addTab(cw, _("Components"))
        # Sons, animations et barre des tâches
        xw = QWidget(); xl = QVBoxLayout(xw)
        self.fx = QPlainTextEdit(); self.fx.setReadOnly(True)
        self.fx_bar = QProgressBar(); self.fx_bar.setRange(0, 100); self.fx_bar.setTextVisible(False)
        row2 = QHBoxLayout()
        for label, fn in ((_("Play a test sound"), self.test_sound), (_("Animation fluidity test"), self.test_animation),
                          (_("Open the Start menu"), lambda: self.open_shell("novara-menu")), (_("Open Quick Settings"), lambda: self.open_shell("novara-quick")),
                          (_("Re-apply the taskbar"), self.reapply_taskbar)):
            b = QPushButton(label); b.clicked.connect(fn); row2.addWidget(b)
        xl.addLayout(row2); xl.addWidget(self.fx_bar); xl.addWidget(self.fx)
        t.addTab(xw, _("Sound, animations and taskbar"))
        # Rapport et journal des actions
        pw = QWidget(); pl = QVBoxLayout(pw)
        self.rep_lbl = QLabel(_("The report is read-only: it changes nothing on the system."))
        self.rep_lbl.setWordWrap(True)
        gb = QPushButton(_("Generate the full diagnostic report"))
        gb.clicked.connect(self.make_report)
        self.actlog = QPlainTextEdit(); self.actlog.setReadOnly(True)
        lb2 = QPushButton(_("Show the action log"))
        lb2.clicked.connect(self.show_actions)
        cp = QPushButton(_("Change the access code…"))
        cp.clicked.connect(self.change_pin)
        for w in (self.rep_lbl, gb, lb2, cp, self.actlog):
            pl.addWidget(w)
        t.addTab(pw, _("Report and log"))

    def test_sound(self):
        debug_core.log_action("sound-test")
        from .runner import run
        for cmd in (["canberra-gtk-play", "-i", "message"], ["paplay", "/usr/share/sounds/freedesktop/stereo/message.oga"],
                    ["pw-play", "/usr/share/sounds/freedesktop/stereo/message.oga"]):
            if shutil.which(cmd[0]):
                r = run(cmd, timeout=8)
                self.fx.appendPlainText((_("Sound played with {tool}.") if r.ok else _("Sound failed with {tool}: ") + r.error).format(tool=cmd[0]))
                return
        self.fx.appendPlainText(_("No sound player found (canberra-gtk-play, paplay or pw-play)."))

    def test_animation(self):
        """Anime la barre pendant 2 s et mesure les vrais intervalles entre images : moyenne, pire cas, images perdues."""
        debug_core.log_action("animation-test")
        import time as _t
        from PyQt5.QtCore import QPropertyAnimation, QEasingCurve
        stamps: list[float] = []
        self._fx_anim = QPropertyAnimation(self.fx_bar, b"value", self)
        self._fx_anim.setDuration(2000); self._fx_anim.setStartValue(0); self._fx_anim.setEndValue(100)
        self._fx_anim.setEasingCurve(QEasingCurve.InOutCubic)
        self._fx_anim.valueChanged.connect(lambda _v: stamps.append(_t.perf_counter()))
        def done():
            gaps = [b - a for a, b in zip(stamps, stamps[1:])]
            if not gaps:
                return self.fx.appendPlainText(_("No frame measured."))
            avg, worst = sum(gaps) / len(gaps) * 1000, max(gaps) * 1000
            dropped = sum(1 for g in gaps if g > 0.034)
            self.fx.appendPlainText(_("Animation: {n} frames, average {avg:.1f} ms, worst {worst:.1f} ms, {dropped} frames above 34 ms.").format(
                n=len(stamps), avg=avg, worst=worst, dropped=dropped))
        self._fx_anim.finished.connect(done)
        self._fx_anim.start()

    def open_shell(self, cmd: str):
        debug_core.log_action("open-" + cmd)
        subprocess.Popen([cmd], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)

    def reapply_taskbar(self):
        debug_core.log_action("taskbar-reapply")
        self.background(lambda: taskbar.apply(settings.load()["taskbar"]), lambda r: self.fx.appendPlainText(str(r) if not isinstance(r, Exception) else _("Error: {e}").format(e=r)))

    def run_text(self, box, action, fn):
        debug_core.log_action(action)
        box.setPlainText(_("Working…"))
        self.background(fn, lambda r: box.setPlainText(str(r) if isinstance(r, Exception) else r))

    def send_test(self):
        lv, title, body, dur = self.n_level.currentData(), self.n_title.text(), self.n_body.text(), self.n_dur.value()
        debug_core.log_action("notification-test", lv)
        r = notify_core.send_timed(lv, title, body, "debug", dur * 1000)
        if not r:
            self.show_error(_("The notification service is not running."))

    def send_all(self):
        debug_core.log_action("notification-test-all")
        for i, lv in enumerate(settings.LEVELS):
            QTimer.singleShot(i * 700, lambda lv=lv: notify_core.send_timed(lv, _(LEVEL_LABELS[lv]), _("Level test"), "debug", 6000))

    def load_logs(self):
        self.run_text(self.logs, "logs", lambda: admin_core.journal(300, self.log_prio.currentData()))

    def load_services(self):
        def work():
            failed = admin_core.failed_units()
            svc = admin_core.list_services()
            procs = [f"{p['pid']} {p['name']} {p['rss'] // 1048576} MiB" for p in monitor_core.top_by_memory(list(monitor_core.processes().values()), 15)]
            out = ["# " + _("Failed units") + "\n" + ("\n".join(failed) or _("none")), "# " + _("Running services") + f" ({len(svc)})"]
            out += [f"{s['unit']}  {s['sub']}  {s['description']}" for s in svc]
            out += ["# " + _("Top processes")] + procs
            return "\n".join(out)
        self.run_text(self.svc, "services", work)

    def load_resources(self):
        def work():
            from .runner import run
            ps = run(["ps", "-eo", "pid,comm,%mem,%cpu", "--sort=-%mem"]).stdout.splitlines()[:16]
            return "\n".join([run(["free", "-m"]).stdout, run(["df", "-h", "/"]).stdout, run(["uptime"]).stdout] + ps)
        self.run_text(self.res, "resources", work)

    def load_network(self):
        def work():
            from .runner import run
            out = admin_core.network_report()
            ping = run(["ping", "-c", "2", "-W", "3", "1.1.1.1"], timeout=15)
            return "\n".join(f"## {k}\n{v}" for k, v in out.items()) + "\n## ping 1.1.1.1\n" + (ping.stdout or ping.error)
        self.run_text(self.net, "network", work)

    def load_hardware(self):
        self.run_text(self.net, "hardware", lambda: "\n".join(f"## {k}\n{v}" for k, v in admin_core.hardware_report().items()))

    def open_apps(self):
        from .runner import run
        debug_core.log_action("open-apps")
        for a in ("settings", "monitor", "files", "security"):
            QTimer.singleShot(0, lambda a=a: __import__("subprocess").Popen([f"/usr/bin/novara-{a}"]))
        self.comp.setPlainText(_("Applications launched."))

    def lock_test(self):
        from .runner import run
        debug_core.log_action("lock-test")
        r = run(["loginctl", "lock-session"])
        self.comp.setPlainText(_("Lock requested.") if r.ok else r.error)

    def taskbar_status(self):
        c = settings.load()["taskbar"]
        self.comp.setPlainText("\n".join(f"{k}: {v}" for k, v in c.items()))

    def accounts_status(self):
        us = users_core.parse_passwd(monitor_core.read("/etc/passwd"), monitor_core.read("/etc/group"))
        lines = []
        for u in us:
            face = f"/usr/share/sddm/faces/{u['name']}.face.icon"
            lines.append(f"{u['name']}  ({u['gecos'] or '—'})  " + (_("photo set") if os.path.exists(face) else _("no photo")))
        self.comp.setPlainText("\n".join(lines))

    def make_report(self):
        def work():
            txt = debug_core.build_report()
            d = os.path.expanduser("~/Documents")
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, "novara-diagnostic-" + __import__("time").strftime("%Y%m%d-%H%M%S") + ".txt")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(txt)
            return _("Report saved: {p}").format(p=p)
        debug_core.log_action("report")
        self.rep_lbl.setText(_("Working…"))
        self.background(work, lambda r: self.rep_lbl.setText(str(r)))

    def show_actions(self):
        try:
            self.actlog.setPlainText(open(debug_core.action_log_path(), encoding="utf-8").read())
        except OSError:
            self.actlog.setPlainText(_("No action recorded."))

    def change_pin(self):
        pin, ok = QInputDialog.getText(self, "Novara", _("New access code (6 digits or more):"), QLineEdit.Password)
        if not ok:
            return
        if not debug_core.valid_pin(pin):
            return self.show_error(_("The code must contain at least 6 digits."))
        debug_core.log_action("pin-change")
        self.background(lambda: admin_core.helper("debug-pin-set", stdin=pin + "\n"),
                        lambda r: self.show_error(_("Could not save the code: {err}").format(err=getattr(r, "error", r))) if isinstance(r, Exception) or not r.ok else None)


# ---------------------------------------------------------------- Centre de contrôle
class ControlCenter(Base):
    GROUPS = [
        ("Network", [("Wi-Fi on", "wifi_on"), ("Wi-Fi off", "wifi_off"), ("Network settings…", "open_network")]),
        ("Bluetooth", [("Enable", "bluetooth_on"), ("Disable", "bluetooth_off"), ("Settings…", "open_bluetooth")]),
        ("Sound", [("Volume +", "volume_up"), ("Volume −", "volume_down"), ("Mute", "volume_mute"), ("Settings…", "open_audio")]),
        ("Display", [("Brightness +", "brightness_up"), ("Brightness −", "brightness_down"), ("Settings…", "open_display")]),
        ("Appearance", [("Novara color scheme", "theme_novara"), ("Theme settings…", "open_theme"), ("Notifications…", "open_notifications")]),
        ("Power", [("Energy…", "open_power"), ("Log out", "logout"), ("Restart", "reboot"), ("Shut down", "poweroff")]),
    ]
    CONFIRM = {"reboot", "poweroff", "logout"}

    def __init__(self):
        super().__init__(_("Novara Control Center"), (760, 520))
        self.status = QLabel("")
        grid = QGridLayout()
        for r, (group, items) in enumerate(self.GROUPS):
            grid.addWidget(QLabel(f"<b>{_(group)}</b>"), r, 0)
            for c, (label, action) in enumerate(items, start=1):
                b = QPushButton(_(label))
                b.setEnabled(controls.available(action))
                if not b.isEnabled():
                    b.setToolTip(_("System tool missing"))
                b.clicked.connect(lambda _=False, a=action: self.do(a))
                grid.addWidget(b, r, c)
        self.root.addLayout(grid)
        row = QHBoxLayout()
        for label, cmd in ((_("Settings"), "novara-settings"), (_("Security"), "novara-security"), (_("Notifications"), "novara-notifications"),
                           (_("System Monitor"), "novara-monitor")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cmd: os.spawnvp(os.P_NOWAIT, c, [c]))
            row.addWidget(b)
        self.root.addLayout(row)
        self.vol = QProgressBar()
        self.root.addWidget(QLabel(_("Volume")))
        self.root.addWidget(self.vol)
        self.root.addWidget(self.status)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh_volume)
        self.timer.start(3000)
        self.refresh_volume()

    def refresh_volume(self):
        from .runner import run
        r = run(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], timeout=3)
        try:
            self.vol.setValue(int(float(r.stdout.split()[1]) * 100)) if r.ok else self.vol.setValue(0)
        except (IndexError, ValueError):
            self.vol.setValue(0)

    def do(self, action: str):
        if action in self.CONFIRM and not self.confirm(_("Confirm this action?")):
            return
        self.status.setText("…")
        self.background(controls.run_action, self._done, action)

    def _done(self, res):
        self.status.setText("" if res_ok(res) else _("Error: {err}").format(err=res_error(res)))
        self.refresh_volume()


# ---------------------------------------------------------------- Sécurité
class Security(Base):
    def __init__(self):
        super().__init__(_("Novara Security"), (760, 580))
        self.summary = QPlainTextEdit()
        self.summary.setReadOnly(True)
        self.ports = QListWidget()
        self.status = QLabel("")
        self.root.addWidget(self.summary)
        self.root.addWidget(QLabel(_("Listening network ports")))
        self.root.addWidget(self.ports)
        row = QHBoxLayout()
        self.fw_on = QPushButton(_("Enable firewall"))
        self.fw_off = QPushButton(_("Disable firewall"))
        self.rule = QPushButton(_("Allow a port…"))
        self.refresh_btn = QPushButton(_("Refresh"))
        for b in (self.fw_on, self.fw_off, self.rule, self.refresh_btn):
            row.addWidget(b)
        self.root.addLayout(row)
        self.spam = QCheckBox(_("Notification anti-spam protection"))
        self.spam.setChecked(settings.load()["antispam"])
        self.spam.toggled.connect(lambda v: settings.save({**settings.load(), "antispam": bool(v)}))
        self.root.addWidget(self.spam)
        self.root.addWidget(self.status)
        self.fw_on.clicked.connect(lambda: self.fw("ufw-enable"))
        self.fw_off.clicked.connect(lambda: self.fw("ufw-disable"))
        self.rule.clicked.connect(self.allow_port)
        self.refresh_btn.clicked.connect(self.refresh)
        self.refresh()

    def refresh(self):
        self.background(security_core.collect, self._collected)

    def _collected(self, info):
        if isinstance(info, Exception):
            self.status.setText(str(info))
            return
        yes, no = _("yes"), _("no")
        ufw = info["ufw"]
        lines = [
            _("Firewall (UFW): {s}").format(s=_("active") if ufw["active"] else _("inactive")),
            _("AppArmor: {s}").format(s=_("enabled") if info["apparmor"]["enabled"] else _("disabled")),
        ]
        if info["apparmor"]["profiles"]:
            lines.append(_("AppArmor profiles loaded: {n}").format(n=info["apparmor"]["profiles"]))
        lines.append(_("Automatic security updates: {s}").format(s=yes if info["auto_updates"] else no))
        lines.append(_("Polkit (privilege authentication): {s}").format(s=yes if info["polkit"] else no))
        if info["root_locked"] is not None:
            lines.append(_("Root account locked: {s}").format(s=yes if info["root_locked"] else no))
        for r in ufw.get("rules", []):
            lines.append("  UFW: " + r)
        self.summary.setPlainText("\n".join(lines))
        self.ports.clear()
        for p in info["listening"]:
            self.ports.addItem(f"{p['proto']}  {p['address']}:{p['port']}")

    def fw(self, cmd):
        if cmd == "ufw-disable" and not self.confirm(_("Disable the firewall? Your computer will be less protected.")):
            return
        self.status.setText(_("Authentication required…"))
        self.background(lambda: admin_core.helper(cmd), self._fw_done)

    def _fw_done(self, res):
        self.status.setText(_("Done.") if res_ok(res) else _("Failed: {err}").format(err=res_error(res)))
        if res_ok(res):
            notify("warning", _("Firewall setting changed"), "", "security")
        self.refresh()

    def allow_port(self):
        text, ok = QInputDialog.getText(self, "Novara", _("Port to allow (e.g. 8080 or 8080/tcp):"))
        if not ok:
            return
        if not admin_core.valid_port_rule(text.strip()):
            self.show_error(_("Invalid port."))
            return
        self.background(lambda: admin_core.helper("ufw-allow", text.strip()), self._fw_done)


# ---------------------------------------------------------------- Récupération
class Recovery(Base):
    def __init__(self):
        super().__init__(_("Novara Recovery"), (720, 560))
        intro = QLabel(_("Repair tools. Each action asks for confirmation; those that modify the system ask for an administrator password."))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        self.root.addWidget(intro)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        for a in recovery_core.ACTIONS:
            b = QPushButton(_(a.title))
            b.setToolTip(_(a.description))
            b.clicked.connect(lambda _=False, act=a: self.run(act))
            self.root.addWidget(b)
        self.root.addWidget(self.log)

    def run(self, act):
        if not self.confirm(_(act.title) + "?\n\n" + _(act.description)):
            return
        self.log.appendPlainText(f"→ {_(act.title)}…")
        self.background(recovery_core.run_action, lambda r, a=act: self.done(a, r), act.id)

    def done(self, act, res):
        out = (res.stdout.strip() if not isinstance(res, Exception) else "") or ""
        self.log.appendPlainText((_("OK") if res_ok(res) else _("Failed") + ": " + res_error(res)) + (("\n" + out) if out else ""))


# ---------------------------------------------------------------- Moniteur système
class Monitor(Base):
    def __init__(self):
        super().__init__(_("System Monitor"), (820, 600))
        self.cpu = QProgressBar()
        self.ram = QProgressBar()
        self.info = QLabel("")
        for t, w in ((_("CPU"), self.cpu), (_("Memory"), self.ram)):
            self.root.addWidget(QLabel(t))
            self.root.addWidget(w)
        self.root.addWidget(self.info)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels([_("PID"), _("Name"), _("CPU %"), _("Memory")])
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.horizontalHeader().setStretchLastSection(True)
        self.root.addWidget(self.table)
        self.kill_btn = QPushButton(_("End selected process"))
        self.kill_btn.clicked.connect(self.kill)
        self.root.addWidget(self.kill_btn)
        self.ncpu = os.cpu_count() or 1
        self.prev_cpu = monitor_core.parse_cpu_times(monitor_core.read("/proc/stat"))
        self.prev_proc = monitor_core.processes()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(2000)
        self.tick()

    def tick(self):
        cur = monitor_core.parse_cpu_times(monitor_core.read("/proc/stat"))
        self.cpu.setValue(int(monitor_core.cpu_percent(self.prev_cpu, cur)))
        self.prev_cpu = cur
        mem = monitor_core.parse_meminfo(monitor_core.read("/proc/meminfo"))
        if mem["total"]:
            self.ram.setValue(int(100 * mem["used"] / mem["total"]))
        self.info.setText(_("Memory used: {u} of {t} — uptime {m} min").format(
            u=sysinfo.human_size(mem["used"]), t=sysinfo.human_size(mem["total"]), m=int(monitor_core.uptime_seconds() // 60)))
        procs = monitor_core.processes()
        rows = monitor_core.process_cpu(self.prev_proc, procs, 2.0)
        self.prev_proc = procs
        rows.sort(key=lambda r: (r["cpu"], r["rss"]), reverse=True)
        rows = rows[:25]
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            for j, v in enumerate((r["pid"], r["name"], f"{r['cpu']:.1f}", sysinfo.human_size(r["rss"]))):
                self.table.setItem(i, j, QTableWidgetItem(str(v)))

    def kill(self):
        row = self.table.currentRow()
        if row < 0:
            return
        pid, name = int(self.table.item(row, 0).text()), self.table.item(row, 1).text()
        if pid == os.getpid() or not self.confirm(_("End process {name} ({pid})?").format(name=name, pid=pid)):
            return
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError as exc:
            self.show_error(str(exc))


# ---------------------------------------------------------------- Gestionnaire d'utilisateurs
class NewUserDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(_("New user"))
        f = QFormLayout(self)
        self.name = QLineEdit()
        self.pw = QLineEdit()
        self.pw.setEchoMode(QLineEdit.Password)
        self.pw2 = QLineEdit()
        self.pw2.setEchoMode(QLineEdit.Password)
        self.admin = QCheckBox(_("Administrator"))
        f.addRow(_("Login"), self.name)
        f.addRow(_("Password"), self.pw)
        f.addRow(_("Confirm password"), self.pw2)
        f.addRow(self.admin)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        f.addRow(bb)


class UserManager(Base):
    def __init__(self):
        super().__init__(_("User Manager"), (680, 480))
        self.list = QListWidget()
        self.status = QLabel("")
        self.root.addWidget(self.list)
        row = QHBoxLayout()
        self.add = QPushButton(_("Add…"))
        self.pw = QPushButton(_("Change password…"))
        self.rm = QPushButton(_("Delete…"))
        self.photo = QPushButton(_("Profile photo…"))
        self.dname = QPushButton(_("Display name…"))
        for b in (self.add, self.pw, self.photo, self.dname, self.rm):
            row.addWidget(b)
        self.root.addLayout(row)
        self.root.addWidget(self.status)
        self.add.clicked.connect(self.add_user)
        self.pw.clicked.connect(self.change_pw)
        self.rm.clicked.connect(self.del_user)
        self.photo.clicked.connect(self.change_photo)
        self.dname.clicked.connect(self.change_dname)
        self.refresh()

    def refresh(self):
        self.users = users_core.parse_passwd(monitor_core.read("/etc/passwd"), monitor_core.read("/etc/group"))
        self.list.clear()
        for u in self.users:
            self.list.addItem(f"{u['name']}  ({u['gecos'] or '—'})  uid={u['uid']}" + ("  [" + _("administrator") + "]" if u["admin"] else ""))

    def selected(self):
        i = self.list.currentRow()
        return self.users[i] if i >= 0 else None

    def add_user(self):
        d = NewUserDialog(self)
        if d.exec_() != QDialog.Accepted:
            return
        name, pw = d.name.text().strip(), d.pw.text()
        ok, why = users_core.valid_password(pw)
        if not users_core.valid_username(name):
            return self.show_error(_("Invalid login (lowercase letters, digits, - and _)."))
        if pw != d.pw2.text():
            return self.show_error(_("Passwords do not match."))
        if not ok:
            return self.show_error(_("Password too short or too weak (8+ characters, mixed case and a digit)."))
        self.background(lambda: admin_core.helper("user-add", name, "admin" if d.admin.isChecked() else "user", stdin=pw + "\n"), self._done)

    def change_pw(self):
        u = self.selected()
        if not u:
            return
        pw, ok = QInputDialog.getText(self, "Novara", _("New password for {u}:").format(u=u["name"]), QLineEdit.Password)
        if not ok:
            return
        good, _why = users_core.valid_password(pw)
        if not good:
            return self.show_error(_("Password too short or too weak (8+ characters, mixed case and a digit)."))
        self.background(lambda: admin_core.helper("user-passwd", u["name"], stdin=pw + "\n"), self._done)

    def change_photo(self):
        u = self.selected()
        if not u:
            return
        path, _f = QFileDialog.getOpenFileName(self, _("Choose a picture"), os.path.expanduser("~"), _("Images (*.png *.jpg *.jpeg *.bmp *.webp)"))
        if not path:
            return
        try:
            png = accounts_core.avatar_png(path)
        except (ValueError, OSError) as exc:
            return self.show_error(_("This picture cannot be used: {err}").format(err=exc))
        self.background(lambda: accounts_core.set_photo(u["name"], png), self._done)

    def change_dname(self):
        u = self.selected()
        if not u:
            return
        name, ok = QInputDialog.getText(self, "Novara", _("Display name for {u}:").format(u=u["name"]), QLineEdit.Normal, u["gecos"])
        if not ok:
            return
        if not accounts_core.valid_display_name(name):
            return self.show_error(_("Invalid display name (1 to 64 characters, no colon or comma)."))
        self.background(lambda: accounts_core.set_display_name(u["name"], name), self._done)

    def del_user(self):
        u = self.selected()
        if not u or not self.confirm(_("Delete user {u}? Their home folder is kept.").format(u=u["name"])):
            return
        self.background(lambda: admin_core.helper("user-del", u["name"]), self._done)

    def _done(self, res):
        self.status.setText(_("Done.") if res_ok(res) else _("Failed: {err}").format(err=res_error(res)))
        self.refresh()


# ---------------------------------------------------------------- Gestionnaire de fichiers
class FileManager(Base):
    def __init__(self, start: str | None = None):
        super().__init__(_("Novara File Manager"), (860, 600))
        self.path = start or os.path.expanduser("~")
        self.clip: str | None = None
        top = QHBoxLayout()
        self.up = QPushButton("↑")
        self.home = QPushButton(_("Home"))
        self.addr = QLineEdit(self.path)
        self.hidden = QCheckBox(_("Hidden files"))
        for w in (self.up, self.home, self.addr, self.hidden):
            top.addWidget(w)
        self.root.addLayout(top)
        self.list = QListWidget()
        self.root.addWidget(self.list)
        row = QHBoxLayout()
        self.btns = {}
        for key, label in (("new", _("New folder")), ("rename", _("Rename")), ("copy", _("Copy")), ("paste", _("Paste")), ("trash", _("Move to trash"))):
            b = QPushButton(label)
            self.btns[key] = b
            row.addWidget(b)
        self.root.addLayout(row)
        self.status = QLabel("")
        self.root.addWidget(self.status)
        self.up.clicked.connect(lambda: self.go(os.path.dirname(self.path)))
        self.home.clicked.connect(lambda: self.go(os.path.expanduser("~")))
        self.addr.returnPressed.connect(lambda: self.go(self.addr.text()))
        self.hidden.toggled.connect(lambda _=False: self.refresh())
        self.list.itemDoubleClicked.connect(self.open_item)
        self.btns["new"].clicked.connect(self.new_folder)
        self.btns["rename"].clicked.connect(self.rename)
        self.btns["copy"].clicked.connect(self.copy)
        self.btns["paste"].clicked.connect(self.paste)
        self.btns["trash"].clicked.connect(self.trash)
        self.refresh()

    def go(self, p: str):
        if os.path.isdir(p):
            self.path = os.path.abspath(p)
            self.refresh()
        else:
            self.status.setText(_("Not a folder: {p}").format(p=p))

    def refresh(self):
        self.addr.setText(self.path)
        self.entries, err = files_core.list_dir(self.path, self.hidden.isChecked())
        self.list.clear()
        for e in self.entries:
            it = QListWidgetItem(vicons.icon("folder" if e["dir"] else "file"), e["name"] + (f"   {e['size_h']}" if e["size_h"] else "") + f"   {e['mtime']}")
            self.list.addItem(it)
        self.status.setText(err or _("{n} item(s)").format(n=len(self.entries)))

    def current(self):
        i = self.list.currentRow()
        return self.entries[i] if i >= 0 else None

    def open_item(self, _item):
        e = self.current()
        if e:
            self.go(e["path"]) if e["dir"] else files_core.open_path(e["path"])

    def _report(self, res):
        self.status.setText(_("Done.") if res.ok else _("Failed: {err}").format(err=res.error))
        self.refresh()

    def new_folder(self):
        name, ok = QInputDialog.getText(self, "Novara", _("Folder name:"))
        if ok:
            self._report(files_core.make_dir(self.path, name))

    def rename(self):
        e = self.current()
        if not e:
            return
        name, ok = QInputDialog.getText(self, "Novara", _("New name:"), text=e["name"])
        if ok:
            self._report(files_core.rename(e["path"], name))

    def copy(self):
        e = self.current()
        self.clip = e["path"] if e else None
        self.status.setText(_("Copied: {n}").format(n=e["name"]) if e else "")

    def paste(self):
        if self.clip:
            self._report(files_core.copy(self.clip, self.path))

    def trash(self):
        e = self.current()
        if e and self.confirm(_("Move “{n}” to the trash?").format(n=e["name"])):
            self._report(files_core.trash(e["path"]))


# ---------------------------------------------------------------- Notifications (historique + réglages)
class NotificationsApp(Base):
    def __init__(self):
        super().__init__(_("Notifications"), (720, 600))
        self.conf = settings.load()
        self.list = QListWidget()
        self.root.addWidget(self.list)
        box = QHBoxLayout()
        self.dnd = QCheckBox(_("Do not disturb (urgent notifications still shown)"))
        self.dnd.setChecked(self.conf["dnd"])
        self.dnd.toggled.connect(self.save)
        self.root.addWidget(self.dnd)
        self.sound = QCheckBox(_("Play a sound when a notification appears"))
        self.sound.setChecked(self.conf["notify_sound"])
        self.sound.toggled.connect(self.save)
        self.root.addWidget(self.sound)
        self.spam = QCheckBox(_("Notification anti-spam protection"))
        self.spam.setChecked(self.conf["antispam"])
        self.spam.toggled.connect(self.save)
        self.root.addWidget(self.spam)
        self.list.itemDoubleClicked.connect(lambda it: notify_core.open_app(it.data(Qt.UserRole + 1) or ""))
        self.levels = {}
        for lv in settings.LEVELS:
            c = QCheckBox(_(LEVEL_LABELS[lv]))
            c.setChecked(self.conf["notify_levels"][lv])
            c.setStyleSheet(f"QCheckBox {{ color: {notify_core.LEVELS[lv]['color']}; }}")
            c.toggled.connect(self.save)
            self.levels[lv] = c
            box.addWidget(c)
        self.root.addLayout(box)
        row = QHBoxLayout()
        for lv in settings.LEVELS:
            b = QPushButton(_("Test: {l}").format(l=_(LEVEL_LABELS[lv])))
            b.clicked.connect(lambda _=False, l=lv: self.test(l))
            row.addWidget(b)
        delete = QPushButton(_("Delete selected"))
        delete.clicked.connect(self.delete_selected)
        row.addWidget(delete)
        clear = QPushButton(_("Clear all"))
        clear.clicked.connect(self.clear)
        row.addWidget(clear)
        self.root.addLayout(row)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(3000)
        self.refresh()

    def save(self, *_a):
        self.conf = settings.save({**self.conf, "dnd": self.dnd.isChecked(), "notify_sound": self.sound.isChecked(), "antispam": self.spam.isChecked(), "notify_levels": {k: v.isChecked() for k, v in self.levels.items()}})

    def refresh(self):
        self.list.clear()
        for e in reversed(notify_core.load_history(limit=200)):
            it = QListWidgetItem(notify_core.format_entry(e))
            it.setData(Qt.UserRole, e["id"])
            it.setData(Qt.UserRole + 1, e.get("app", ""))
            it.setForeground(QColor(notify_core.LEVELS[notify_core.normalize_level(e.get("level", "normal"))]["color"]))
            self.list.addItem(it)

    def test(self, lv):
        notify_core.send(lv, _("Test notification"), _(LEVEL_LABELS[lv]), "notifications")
        QTimer.singleShot(500, self.refresh)

    def delete_selected(self):
        for it in self.list.selectedItems():
            notify_core.delete(it.data(Qt.UserRole))
        self.refresh()

    def clear(self):
        if self.confirm(_("Clear the notification history?")):
            notify_core.clear_history()
            self.refresh()


# ---------------------------------------------------------------- Outils développeur / administrateur
class DevTools(Base):
    def __init__(self):
        super().__init__(_("Developer & Admin Tools"), (900, 640))
        tabs = QTabWidget()
        self.root.addWidget(tabs)
        # Services
        sv = QWidget()
        sl = QVBoxLayout(sv)
        self.services = QListWidget()
        sl.addWidget(self.services)
        row = QHBoxLayout()
        for label, fn in ((_("Refresh"), self.load_services), (_("Restart"), lambda: self.svc("service-restart")), (_("Stop"), lambda: self.svc("service-stop"))):
            b = QPushButton(label)
            b.clicked.connect(fn)
            row.addWidget(b)
        sl.addLayout(row)
        self.svc_status = QLabel("")
        sl.addWidget(self.svc_status)
        tabs.addTab(sv, _("Services"))
        # Journal
        jv = QWidget()
        jl = QVBoxLayout(jv)
        self.prio = QComboBox()
        for p in ("err", "warning", "notice", "info"):
            self.prio.addItem(p, p)
        self.prio.setCurrentIndex(1)
        self.journal = QPlainTextEdit()
        self.journal.setReadOnly(True)
        jr = QHBoxLayout()
        jb = QPushButton(_("Load journal"))
        jb.clicked.connect(self.load_journal)
        jf = QPushButton(_("Full journal (administrator)"))
        jf.clicked.connect(self.load_full_journal)
        for w in (self.prio, jb, jf):
            jr.addWidget(w)
        jl.addLayout(jr)
        jl.addWidget(self.journal)
        tabs.addTab(jv, _("Journal"))
        # Matériel / Réseau
        self.hw = QPlainTextEdit()
        self.hw.setReadOnly(True)
        self.net = QPlainTextEdit()
        self.net.setReadOnly(True)
        tabs.addTab(self.hw, _("Hardware"))
        tabs.addTab(self.net, _("Network"))
        self.load_services()
        self.load_journal()
        hw = admin_core.hardware_report()
        self.hw.setPlainText("\n\n".join(f"== {k} ==\n{v}" for k, v in hw.items()))
        nw = admin_core.network_report()
        self.net.setPlainText("\n\n".join(f"== {k} ==\n{v}" for k, v in nw.items()))

    def load_services(self):
        self.svcs = admin_core.list_services()
        self.services.clear()
        for s in self.svcs:
            self.services.addItem(f"{s['unit']}   {s['sub']}   {s['description']}")

    def svc(self, cmd):
        i = self.services.currentRow()
        if i < 0:
            return
        unit = self.svcs[i]["unit"]
        if not admin_core.valid_unit(unit):
            return self.show_error(_("This service is protected."))
        if not self.confirm(f"{unit}?"):
            return
        self.background(lambda: admin_core.helper(cmd, unit), lambda r: (self.svc_status.setText(_("Done.") if res_ok(r) else res_error(r)), self.load_services()))

    def load_journal(self):
        self.journal.setPlainText(admin_core.journal(300, self.prio.currentData()))

    def load_full_journal(self):
        self.background(lambda: admin_core.helper("journal-full"), lambda r: self.journal.setPlainText(r.stdout if res_ok(r) else res_error(r)))


# ---------------------------------------------------------------- Bienvenue
class Welcome(Base):
    def __init__(self, first_run: bool):
        super().__init__(_("Welcome to Novara OS"), (560, 560))
        self.first_run = first_run
        info = sysinfo.collect()
        self.root.addWidget(QLabel(f"Novara OS Belgrade {__version__} (build {ota_core.local_build()}) — {info['kernel']}"))
        self.root.addWidget(QLabel(_("Your system is ready. A few useful shortcuts:")))
        credit = QLabel(_("Developed by Novara Développement Team"))
        credit.setObjectName("muted")
        self.root.addWidget(credit)
        for label, cmd in ((_("Control Center"), "novara-control-center"), (_("Settings"), "novara-settings"), (_("Updates"), "novara-updater"),
                           (_("Store"), "novara-store"), (_("System Information"), "novara-sysinfo")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, c=cmd: os.spawnvp(os.P_NOWAIT, c, [c]))
            self.root.addWidget(b)
        self.never = QCheckBox(_("Do not show at startup"))
        self.never.setChecked(first_run)
        self.root.addWidget(self.never)

    def closeEvent(self, e):
        if self.never.isChecked():
            os.makedirs(settings.config_dir(), exist_ok=True)
            open(os.path.join(settings.config_dir(), "welcome-done"), "w").close()
        super().closeEvent(e)


# ---------------------------------------------------------------- Démon de notifications (D-Bus)
def app_label(app: str) -> str:
    """Nom lisible (traduit) de l'application d'origine d'une notification."""
    names = {"novara": "Novara", "cli": "Novara", "debug-cli": "Novara", "updater": _("Updates"), "security": _("Security"), "store": _("Store"), "settings": _("Settings"),
             "files": _("Files"), "monitor": _("Monitor"), "debug": _("Novara Debug"), "notifications": _("Notifications"),
             "devtools": _("Developer tools"), "users": _("Accounts"), "recovery": _("Recovery"), "sysinfo": _("System information")}
    return names.get(app) or (app[:1].upper() + app[1:] if app else "Novara")


class CloseBar(QWidget):
    """Petit trait discret : ferme la notification à l'écran (elle reste dans l'historique du Centre de contrôle)."""
    clicked = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.setFixedSize(40, 20)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(_("Dismiss (kept in the Control Center)"))
        self.hover = False
        self.setMouseTracking(True)

    def enterEvent(self, e):
        self.hover = True; self.update()

    def leaveEvent(self, e):
        self.hover = False; self.update()

    def mousePressEvent(self, e):
        self.clicked.emit()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(255, 255, 255, 230 if self.hover else 110))
        p.drawRoundedRect(8, 8, 24, 4, 2, 2)


def popup_open() -> bool:
    """Vrai si le menu Démarrer ou les Quick Settings sont ouverts (leur fichier pid pointe un processus vivant)."""
    rt = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
    for n in ("menu", "quick"):
        try:
            os.kill(int(open(os.path.join(rt, f"novara-{n}.pid")).read()), 0)
            return True
        except (OSError, ValueError):
            continue
    return False


class Toast(QWidget):
    OPEN: list["Toast"] = []
    HELD: list["Toast"] = []        # en attente : jamais au-dessus du menu Démarrer / des Quick Settings
    _poll: QTimer | None = None
    TITLE = "Notification Novara"

    def __init__(self, level: str, title: str, body: str, timeout_ms: int | None = None, app: str = "novara"):
        super().__init__(None, Qt.ToolTip | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setWindowTitle(Toast.TITLE)
        self.setAttribute(Qt.WA_DeleteOnClose, True)      # une notification fermée n'existe plus (ni fenêtre, ni mémoire)
        self.setAttribute(Qt.WA_TranslucentBackground, True)   # coins réellement transparents (pas de carré sombre autour de la carte)
        color = notify_core.LEVELS[level]["color"]
        conf = settings.load()
        t = themes.THEMES[conf["theme"]]
        self.setStyleSheet(
            "QWidget#toast { background: transparent; border: none; }"
            f"QLabel {{ background: transparent; color: {t['text']}; }}"
            "QLabel#app { color: rgba(255,255,255,150); font-size: 11px; }"
            "QLabel#title { font-size: 14px; font-weight: 600; }"
            "QLabel#body { color: rgba(255,255,255,200); font-size: 13px; }"
            f"QProgressBar {{ background: transparent; border: none; }} QProgressBar::chunk {{ background: {color}; border-radius: 1px; }}")
        self.setObjectName("toast")
        self.fill = QColor(t["surface"])
        self.fill.setAlpha(240)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 10, 10)
        lay.setSpacing(3)
        head = QHBoxLayout()
        head.setSpacing(7)
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {color}; font-size: 9px;")
        head.addWidget(dot)
        who = QLabel(f"{app_label(app)} · {time.strftime('%H:%M')}")
        who.setObjectName("app")
        head.addWidget(who, 1)
        self.bar = CloseBar()
        self.bar.clicked.connect(self.dismiss)
        head.addWidget(self.bar, 0, Qt.AlignTop)
        lay.addLayout(head)
        h = QLabel(title)
        h.setObjectName("title")
        h.setWordWrap(True)
        lay.addWidget(h)
        if body:
            b = QLabel(body if len(body) <= 220 else body[:219] + "…")
            b.setObjectName("body")
            b.setWordWrap(True)
            b.setMaximumHeight(3 * b.fontMetrics().lineSpacing() + 4)
            lay.addWidget(b)
        self.prog = QProgressBar()
        self.prog.setRange(0, 1000)
        self.prog.setValue(1000)
        self.prog.setTextVisible(False)
        self.prog.setFixedHeight(2)
        lay.addSpacing(4)
        lay.addWidget(self.prog)
        self.setFixedWidth(360)
        self.adjustSize()
        self.level, self.app = level, app
        self.animated = bool(conf.get("animations", True))
        self.timeout = notify_core.LEVELS[level]["timeout_ms"] if timeout_ms is None else max(0, min(600000, timeout_ms))
        self.prog.setVisible(bool(self.timeout))           # trait de temps restant (absent pour les notifications persistantes)
        self.closing = False
        self.anim_in = self.anim_out = None

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 18, 18)
        p.fillPath(path, QBrush(self.fill))
        p.setPen(QPen(QColor(255, 255, 255, 30), 1))
        p.drawPath(path)

    # --- interactions
    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            notify_core.open_app(self.app)      # clic : ouvre l'application d'origine (si connue)
        self.dismiss()

    def dismiss(self):
        """Ferme à l'écran (fondu) SANS supprimer de l'historique."""
        if self.closing:
            return
        self.closing = True
        if self in Toast.HELD:
            Toast.HELD.remove(self)
        if self.animated and self.isVisible():
            self.anim_out = QPropertyAnimation(self, b"windowOpacity", self)
            self.anim_out.setDuration(160)
            self.anim_out.setStartValue(self.windowOpacity())
            self.anim_out.setEndValue(0.0)
            self.anim_out.finished.connect(self.close)
            self.anim_out.start()
        else:
            self.close()

    def closeEvent(self, e):
        if self in Toast.OPEN:
            Toast.OPEN.remove(self)
        Toast.layout_all()
        super().closeEvent(e)

    @staticmethod
    def layout_all():
        geo = QApplication.desktop().availableGeometry()
        y = geo.top() + 12
        for t in Toast.OPEN:
            t.move(geo.right() - t.width() - 12, y)
            y += t.height() + 8

    # --- affichage
    def present(self):
        if popup_open():
            Toast.HELD.append(self)
            Toast._ensure_poll()
            return
        self._display()

    def _display(self):
        Toast.OPEN.append(self)
        Toast.layout_all()
        if self.animated:
            self.setWindowOpacity(0.0)
        self.show()
        if self.animated:
            end = self.pos()
            self.anim_in = QPropertyAnimation(self, b"windowOpacity", self)
            self.anim_in.setDuration(200)
            self.anim_in.setStartValue(0.0)
            self.anim_in.setEndValue(1.0)
            slide = QPropertyAnimation(self, b"pos", self)
            slide.setDuration(220)
            slide.setStartValue(end + QPoint(36, 0))
            slide.setEndValue(end)
            slide.setEasingCurve(QEasingCurve.OutCubic)
            self.slide = slide
            self.anim_in.start()
            slide.start()
        if self.timeout:
            QTimer.singleShot(self.timeout, self.dismiss)       # décompte à partir de l'affichage réel
            self.prog_anim = QPropertyAnimation(self.prog, b"value", self)
            self.prog_anim.setDuration(self.timeout)
            self.prog_anim.setStartValue(1000)
            self.prog_anim.setEndValue(0)
            self.prog_anim.start()
        notify_core.play_sound(self.level, settings.load())

    @staticmethod
    def _ensure_poll():
        if Toast._poll is None:
            Toast._poll = QTimer()
            Toast._poll.timeout.connect(Toast._release)
        if not Toast._poll.isActive():
            Toast._poll.start(400)

    @staticmethod
    def _release():
        if popup_open():
            return
        Toast._poll.stop()
        held, Toast.HELD = Toast.HELD, []
        for t in held:
            if not t.closing:
                t._display()


class NotificationService(QObject):
    """Service D-Bus de session `org.novara.Notifications` : Send / SendTimed (→ id), Count, Delete, ClearAll."""

    Q_CLASSINFO("D-Bus Interface", "org.novara.Notifications")

    def __init__(self):
        super().__init__()
        notify_core.publish_count(notify_core.count())      # l'état en mémoire est recréé à chaque démarrage depuis le disque

    antispam = notify_core.AntiSpam()

    def _post(self, level, title, body, app, timeout_ms=None):
        level = notify_core.normalize_level(level)
        entry = notify_core.record(level, title, body, app)
        conf = settings.load()
        verdict = self.antispam.check(app, level, conf.get("antispam", True))
        if verdict == "summary":
            Toast("warning", _("Too many notifications"),
                  _("{a} is sending many notifications. The next ones are kept in the history.").format(a=app_label(app)),
                  None, "security").present()
        elif verdict == "show" and notify_core.should_show(level, conf):
            Toast(level, title, body, timeout_ms, app).present()
        return entry["id"]

    @pyqtSlot(str, str, str, str, result=int)
    def Send(self, level, title, body, app):
        return self._post(level, title, body, app)

    @pyqtSlot(str, str, str, str, int, result=int)
    def SendTimed(self, level, title, body, app, timeout_ms):
        """Comme Send, avec une durée d'affichage choisie (ms ; 0 = jusqu'à fermeture). Utilisé par Novara Debug."""
        return self._post(level, title, body, app, timeout_ms)

    @pyqtSlot(result=int)
    def Count(self):
        return notify_core.count()

    @pyqtSlot(int, result=bool)
    def Delete(self, entry_id):
        return notify_core.delete(entry_id)

    @pyqtSlot()
    def ClearAll(self):
        notify_core.clear_history()


def run_daemon(app: QApplication) -> int:
    from PyQt5.QtDBus import QDBusConnection
    bus = QDBusConnection.sessionBus()
    if not bus.isConnected() or not bus.registerService(notify_core.DBUS_SERVICE):
        print("novara-notificationd : service déjà actif ou bus de session indisponible", file=sys.stderr)
        return 1
    svc = NotificationService()
    bus.registerObject(notify_core.DBUS_PATH, svc, QDBusConnection.ExportAllSlots)
    app.setQuitOnLastWindowClosed(False)
    return app.exec_()


WINDOWS = {
    "sysinfo": SystemInfo, "updater": Updater, "store": Store, "control-center": ControlCenter, "settings": Settings,
    "security": Security, "recovery": Recovery, "monitor": Monitor, "users": UserManager, "files": FileManager,
    "notifications": NotificationsApp, "devtools": DevTools, "debug": DebugWindow
}
SHELL_WINDOWS = ("settings", "menu", "quick")   # fenêtres définies dans shell_ui (chargées à la demande)


def main(app_name: str, argv: list[str] | None = None) -> int:
    argv = sys.argv if argv is None else argv
    if app_name == "welcome" and "--first-run" in argv:
        if os.path.exists(os.path.join(settings.config_dir(), "welcome-done")):
            return 0
    app = QApplication(argv)
    apply_look(app)
    if app_name == "notificationd":
        return run_daemon(app)
    if app_name in SHELL_WINDOWS:
        from . import shell_ui
        win = shell_ui.create(app_name, argv)
        if win is None:
            return 0
    else:
        win = Welcome("--first-run" in argv) if app_name == "welcome" else WINDOWS[app_name]()
    win.show()
    return app.exec_()
