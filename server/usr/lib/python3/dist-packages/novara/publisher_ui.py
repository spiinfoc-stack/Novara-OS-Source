"""Interface de Novara Update Publisher (édition Novara OS Server). Toute la logique est dans publisher_core."""

from __future__ import annotations

import grp
import os
import sys
import threading

from PyQt5.QtCore import QObject, pyqtSignal
from PyQt5.QtWidgets import (QApplication, QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QLineEdit,
                             QListWidget, QMessageBox, QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from . import ota_core, publisher_core as pc
from .i18n import _
from .ui import Base, apply_look


class Bridge(QObject):
    """Relie le thread de publication à l'interface : progression et confirmation (qui doit se faire dans le thread graphique)."""
    step = pyqtSignal(int, str, str)
    ask = pyqtSignal(object)
    finished = pyqtSignal(object)

    def __init__(self):
        super().__init__()
        self._evt = threading.Event()
        self._answer = False

    def confirm_from_worker(self, summary: dict) -> bool:
        self._evt.clear()
        self.ask.emit(summary)
        self._evt.wait()
        return self._answer

    def answer(self, ok: bool):
        self._answer = ok
        self._evt.set()


class Publisher(Base):
    def __init__(self):
        super().__init__(_("Novara Update Publisher"), (960, 720))
        self.keys, self.hist = pc.KeyStore(), pc.History()
        self.uploader_factory = pc.GhUploader
        self.bridge = Bridge()
        self.bridge.step.connect(self.on_step)
        self.bridge.ask.connect(self.on_ask)
        self.bridge.finished.connect(self.on_finished)
        tabs = QTabWidget()
        self.root.addWidget(tabs)
        tabs.addTab(self._home(), _("Overview"))
        tabs.addTab(self._form(), _("New update"))
        tabs.addTab(self._history(), _("History"))
        self.refresh()

    # -- écran principal
    def _home(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        row = QHBoxLayout()
        self.keygen_btn = QPushButton(_("Create the signing key"))
        self.backup_btn = QPushButton(_("Back up the key (encrypted)"))
        refresh = QPushButton(_("Refresh"))
        for b in (self.keygen_btn, self.backup_btn, refresh):
            row.addWidget(b)
        lay.addLayout(row)
        lay.addStretch(1)
        self.keygen_btn.clicked.connect(self.do_keygen)
        self.backup_btn.clicked.connect(self.do_backup)
        refresh.clicked.connect(self.refresh)
        return w

    def refresh(self):
        info, sm, ks = ota_core.local_info(), self.hist.summary(), self.keys.status(ota_core.PUBKEY)
        if not ks["present"]:
            keytxt = _("none (create it first)")
        else:
            keytxt = _("present, encrypted, id {i}").format(i=ks["key_id"]) if ks["encrypted"] else _("present but NOT encrypted")
            keytxt += " · " + (_("matches the key shipped in the system") if ks["matches_shipped"] else _("differs from the key shipped in the system (use key rotation)"))
        self.status.setText("\n".join([
            _("Current Novara build: {b}").format(b=info.get("build", 0)),
            _("Last published: {v} (build {b}), channel {c}").format(v=sm["last_version"] or "—", b=sm["last_build"], c=sm["last_channel"] or "—"),
            _("Publications: {n} ({f} failed)").format(n=sm["count"], f=sm["failed"]),
            _("Signing key: {k}").format(k=keytxt),
            _("GitHub: checking…"),
        ]))
        self.keygen_btn.setEnabled(not ks["present"])
        self.backup_btn.setEnabled(ks["present"])
        self.background(lambda: pc.GhUploader().status(), self._gh_state)
        if hasattr(self, "hist_list"):
            self.fill_history()

    def _gh_state(self, res):
        lines = self.status.text().splitlines()[:-1]
        ok = not isinstance(res, Exception) and res.get("connected")
        lines.append(_("GitHub: connected") if ok else _("GitHub: not connected (run `gh auth login`)"))
        self.status.setText("\n".join(lines))

    def _need_admin(self) -> bool:
        try:
            ok = os.getlogin() in grp.getgrnam("sudo").gr_mem or os.geteuid() == 0
        except (KeyError, OSError):
            ok = False
        if not ok:
            self.show_error(_("This action requires an administrator account."))
        return ok

    def do_keygen(self):
        if not self._need_admin():
            return
        pw, ok = QInputDialog.getText(self, "Novara", _("Passphrase for the signing key (12 characters minimum):"), QLineEdit.Password)
        if not ok:
            return
        pw2, ok = QInputDialog.getText(self, "Novara", _("Repeat the passphrase:"), QLineEdit.Password)
        if not ok or pw != pw2:
            return self.show_error(_("The passphrases differ."))
        try:
            kid = self.keys.generate(pw)
        except ValueError as exc:
            return self.show_error(str(exc))
        QMessageBox.information(self, "Novara", _("Key created: {k}. Back it up now, the passphrase cannot be recovered.").format(k=kid))
        self.refresh()

    def do_backup(self):
        d = QFileDialog.getExistingDirectory(self, _("Backup folder (removable media)"))
        if d:
            self.keys.backup(d)
            QMessageBox.information(self, "Novara", _("Encrypted backup written. Keep it offline, with the passphrase stored separately."))

    # -- création d'une mise à jour
    def _form(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        f = QFormLayout()
        self.src = QLineEdit()
        pick = QPushButton(_("Browse…"))
        r = QHBoxLayout()
        r.addWidget(self.src)
        r.addWidget(pick)
        pick.clicked.connect(lambda: self.src.setText(QFileDialog.getExistingDirectory(self, _("Folder to publish")) or self.src.text()))
        self.version = QLineEdit("1.1.0")
        self.build = QSpinBox()
        self.build.setRange(1, 99_999_999)
        self.build.setValue(max(self.hist.last_build() + 1, ota_core.local_build() + 1))
        self.channel = QComboBox()
        for c, label in (("beta", "BETA"), ("stable", "STABLE PUBLIC"), ("security", "SECURITY")):
            self.channel.addItem(label, c)
        self.severity = QComboBox()
        for s in pc.SEVERITIES:
            self.severity.addItem(s, s)
        self.severity.setEnabled(False)
        self.channel.currentIndexChanged.connect(lambda: self.severity.setEnabled(self.channel.currentData() == "security"))
        self.title_e = QLineEdit()
        self.desc, self.news, self.fixes, self.known, self.instr = (QPlainTextEdit() for _i in range(5))
        for e in (self.desc, self.news, self.fixes, self.known, self.instr):
            e.setMaximumHeight(70)
        self.encrypt = QCheckBox(_("Encrypt the archive (AES-256-GCM, system key)"))
        self.encrypt.setChecked(os.path.exists(ota_core.ENC_KEY))
        self.encrypt.setEnabled(os.path.exists(ota_core.ENC_KEY))
        for label, widget in ((_("Files to publish (folder)"), r), (_("Version"), self.version), (_("Build"), self.build), (_("Channel"), self.channel),
                              (_("Severity (security)"), self.severity), (_("Title"), self.title_e), (_("Description"), self.desc),
                              (_("What's new (one per line)"), self.news), (_("Bug fixes (one per line)"), self.fixes),
                              (_("Known issues (one per line)"), self.known), (_("Special instructions"), self.instr), ("", self.encrypt)):
            f.addRow(label, widget)
        lay.addLayout(f)
        row = QHBoxLayout()
        self.dry_btn = QPushButton(_("Check only (no publication)"))
        self.pub_btn = QPushButton(_("Publish the update"))
        row.addWidget(self.dry_btn)
        row.addWidget(self.pub_btn)
        lay.addLayout(row)
        self.bar = QProgressBar()
        self.bar.setRange(0, len(pc.STEPS))
        self.steps = QListWidget()
        lay.addWidget(self.bar)
        lay.addWidget(self.steps)
        self.dry_btn.clicked.connect(lambda: self.start(True))
        self.pub_btn.clicked.connect(lambda: self.start(False))
        return w

    def spec(self) -> pc.ReleaseSpec:
        lines = lambda e: [l.strip() for l in e.toPlainText().splitlines() if l.strip()]
        return pc.ReleaseSpec(source_dir=self.src.text().strip(), version=self.version.text().strip(), build=self.build.value(),
                              channel=self.channel.currentData(), title=self.title_e.text(), description=self.desc.toPlainText().strip(),
                              news=lines(self.news), fixes=lines(self.fixes), known=lines(self.known), instructions=self.instr.toPlainText().strip(),
                              severity=self.severity.currentData() if self.channel.currentData() == "security" else "",
                              encrypt_key_file=ota_core.ENC_KEY if self.encrypt.isChecked() else "")

    def start(self, dry: bool):
        if not self._need_admin():
            return
        if not self.keys.exists():
            return self.show_error(_("Create the signing key first."))
        pw, ok = QInputDialog.getText(self, "Novara", _("Signing key passphrase:"), QLineEdit.Password)
        if not ok:
            return
        spec = self.spec()
        self.steps.clear()
        self.bar.setValue(0)
        self.pub_btn.setEnabled(False)
        self.dry_btn.setEnabled(False)

        def work():
            try:
                res = pc.publish(spec, self.keys, pw, self.uploader_factory(), self.hist, self.bridge.confirm_from_worker,
                                 lambda i, n, s: self.bridge.step.emit(i, n, s), dry_run=dry)
                self.bridge.finished.emit(res)
            except Exception as exc:
                self.bridge.finished.emit(exc)
        threading.Thread(target=work, daemon=True).start()

    def on_step(self, i: int, name: str, state: str):
        self.steps.addItem(f"{i:02d}. {name} — {state}")
        if state.startswith("ok"):
            self.bar.setValue(i)

    def on_ask(self, s: dict):
        typed, ok = QInputDialog.getText(self, "Novara", _("Publish version {v} (build {b}) on channel {c}?\n{n} files, key {k}.\nType the version number to confirm:").format(
            v=s["version"], b=s["build"], c=s["channel"], n=s["files"], k=s["key_id"]))
        self.bridge.answer(bool(ok) and typed.strip() == s["version"])

    def on_finished(self, res):
        self.pub_btn.setEnabled(True)
        self.dry_btn.setEnabled(True)
        if isinstance(res, Exception):
            self.show_error(str(res))
        elif res.get("status") == "dry-run":
            QMessageBox.information(self, "Novara", _("Checks passed: signature valid, application and rollback tested. Nothing was sent."))
        else:
            QMessageBox.information(self, "Novara", _("Update published: {u}").format(u=res["url"]))
        self.refresh()

    # -- historique
    def _history(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        self.hist_list = QListWidget()
        lay.addWidget(self.hist_list)
        self.fill_history()
        return w

    def fill_history(self):
        self.hist_list.clear()
        for e in reversed(self.hist.entries()):
            if e.get("status") == "published":
                self.hist_list.addItem(f"{e['date']} · {e['version']} (b{e['build']}) · {e['channel']} · {e['url']}")
            else:
                self.hist_list.addItem(f"{e.get('date', '')} · {_('FAILED')} · {e.get('version', '')} (b{e.get('build', '')}) · {e.get('error', '')}")


def main() -> int:
    if ota_core.edition() != "server":
        print("Novara Update Publisher n'est disponible que sur l'édition Novara OS Server.", file=sys.stderr)
        return 3
    app = QApplication(sys.argv)
    apply_look(app)
    win = Publisher()
    win.show()
    return app.exec_()
