"""Interface du bureau Novara : menu Démarrer, Centre de contrôle (en bas à droite) et Paramètres Novara.

Chargé à la demande depuis ui.main(). Toute la logique (applications, état réseau/son/etc.) est dans apps_core / quick_core."""

from __future__ import annotations

import os
import signal
import subprocess
import sys
import time

from PyQt5.QtCore import QEasingCurve, QFileSystemWatcher, QPoint, QPropertyAnimation, QRectF, QSize, Qt, QTimer, QParallelAnimationGroup
from PyQt5.QtGui import QBrush, QColor, QIcon, QPainter, QPainterPath, QPen
from PyQt5.QtWidgets import (
    QApplication, QCheckBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QScrollArea, QSlider, QStackedWidget, QVBoxLayout, QWidget, QMenu, QComboBox,
)

from . import apps_core, controls, notify_core, quick_core, settings, sysinfo, themes, vicons, __version__
from .i18n import _
from . import ui as base_ui

GLASS_FILL = QColor(30, 12, 26, 214)       # verre dépoli mat : translucide, sans reflet brillant
GLASS_EDGE = QColor(255, 255, 255, 34)


def enable_blur(widget: QWidget) -> None:
    """Demande à KWin de flouter l'arrière-plan derrière la fenêtre (sans effet si KWin/xprop absents)."""
    try:
        subprocess.Popen(["xprop", "-id", str(int(widget.winId())), "-f", "_KDE_NET_WM_BLUR_BEHIND_REGION", "32c",
                          "-set", "_KDE_NET_WM_BLUR_BEHIND_REGION", "0"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        pass


def launch(argv: list[str]) -> None:
    try:
        subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except OSError as exc:
        base_ui.notify("warning", "Novara", str(exc))


def launch_app(app: dict) -> None:
    if os.path.exists("/usr/bin/gio"):
        launch(["gio", "launch", app["path"]])
    else:
        launch(apps_core.exec_argv(app["exec"]))


class GlassPopup(QWidget):
    """Fenêtre flottante en verre mat : coins arrondis, bord fin, fermeture à la perte du focus."""
    STYLE = """
    QLabel { color: #f6e9f0; background: transparent; }
    QLabel#muted { color: rgba(246,233,240,150); }
    QLineEdit { background: rgba(255,255,255,26); color: #fff; border: 1px solid rgba(255,255,255,40); border-radius: 16px; padding: 8px 14px; }
    QPushButton { background: rgba(255,255,255,18); color: #f6e9f0; border: none; border-radius: 14px; padding: 8px 14px; text-align: left; }
    QPushButton:hover { background: rgba(255,255,255,40); }
    QPushButton:checked { background: rgba(224,36,94,215); }
    QPushButton#round { border-radius: 19px; padding: 0; text-align: center; }
    QPushButton:disabled { color: rgba(246,233,240,90); }
    QPushButton#flat { background: transparent; border: none; }
    QPushButton#flat:hover { background: rgba(255,255,255,36); }
    QListWidget { background: transparent; border: none; color: #f6e9f0; outline: 0; }
    QListWidget::item { padding: 7px 10px; border-radius: 10px; }
    QListWidget::item:selected, QListWidget::item:hover { background: rgba(255,255,255,40); }
    QSlider::groove:horizontal { height: 6px; background: rgba(255,255,255,50); border-radius: 3px; }
    QSlider::sub-page:horizontal { background: #e0245e; border-radius: 3px; }
    QSlider::handle:horizontal { width: 16px; margin: -6px 0; border-radius: 8px; background: #fff; }
    
    QScrollBar:vertical { width: 6px; background: transparent; margin: 2px 0; border: none; }
    QScrollBar::handle:vertical { background: rgba(255,255,255,55); border-radius: 3px; min-height: 28px; }
    QScrollBar::handle:vertical:hover { background: rgba(255,255,255,110); }
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; border: none; background: none; }
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
    """

    def __init__(self, size: tuple[int, int]):
        super().__init__(None, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.setStyleSheet(self.STYLE)
        self.resize(*size)

    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        path = QPainterPath()
        path.addRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 22, 22)
        p.fillPath(path, QBrush(GLASS_FILL))
        p.setPen(QPen(GLASS_EDGE, 1))
        p.drawPath(path)

    def place(self, anchor: str) -> None:
        """Place la fenêtre au-dessus de la barre des tâches (bas de l'écran), centrée ou à droite."""
        geo = QApplication.primaryScreen().availableGeometry()
        gap = 10
        x = geo.center().x() - self.width() // 2 if anchor == "center" else geo.right() - self.width() - gap
        self.move(max(geo.left() + gap, x), geo.bottom() - self.height() - gap)

    def showEvent(self, e):
        super().showEvent(e)
        enable_blur(self)
        if settings.load().get("animations", True):          # apparition : fondu + glissement de 14 px (160 ms), légère pour le GPU
            end = self.pos()
            self.move(end + QPoint(0, 14))
            self.setWindowOpacity(0.0)
            fade = QPropertyAnimation(self, b"windowOpacity", self)
            fade.setDuration(160); fade.setStartValue(0.0); fade.setEndValue(1.0)
            slide = QPropertyAnimation(self, b"pos", self)
            slide.setDuration(180); slide.setStartValue(end + QPoint(0, 14)); slide.setEndValue(end)
            slide.setEasingCurve(QEasingCurve.OutCubic)
            self._anim = QParallelAnimationGroup(self)
            self._anim.addAnimation(fade); self._anim.addAnimation(slide)
            self._anim.start()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(e)


# ---------------------------------------------------------------- Menu Démarrer
class StartMenu(GlassPopup):
    def __init__(self):
        super().__init__((640, 700))
        conf = settings.load()
        self.pinned_ids = [d for d in conf["taskbar"]["pinned"]]
        self.apps = apps_core.load_apps(lang="fr" if conf["language"] in ("fr", "auto") else "en")
        self.by_id = {a["id"]: a for a in self.apps}
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 22, 24, 18)
        self.search = QLineEdit()
        self.search.setPlaceholderText(_("Search apps, files and settings"))
        self.search.textChanged.connect(self.refresh)
        self.search.returnPressed.connect(self.open_first)
        lay.addWidget(self.search)
        self.title = QLabel("")
        self.title.setObjectName("muted")
        lay.addWidget(self.title)
        self.list = QListWidget()
        self.list.setIconSize(QSize(28, 28))
        self.list.itemActivated.connect(self.activate)
        self.list.itemClicked.connect(self.activate)
        lay.addWidget(self.list, 1)
        foot = QHBoxLayout()
        name = os.environ.get("USER", "")
        try:
            import pwd
            name = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0] or name
        except (ImportError, KeyError):
            pass
        face = os.path.expanduser("~/.face")
        who = QPushButton("  " + name)
        who.setObjectName("flat")
        if os.path.exists(face):
            who.setIcon(QIcon(face))
            who.setIconSize(QSize(32, 32))
        who.clicked.connect(lambda: self.open_settings("accounts"))
        foot.addWidget(who)
        foot.addStretch(1)
        sett = QPushButton(_("Settings"))
        sett.setObjectName("flat")
        sett.clicked.connect(lambda: self.open_settings(""))
        foot.addWidget(sett)
        power = vicons.IconButton("power", _("Power"), 18, 3)
        power.setObjectName("flat")
        power.clicked.connect(lambda: power_menu(self, power))
        foot.addWidget(power)
        lay.addLayout(foot)
        self.refresh("")
        self.place("center")

    def refresh(self, text: str):
        self.list.clear()
        q = text.strip()
        if not q:
            self.title.setText(_("Pinned"))
            for ident in self.pinned_ids:
                if ident in self.by_id:
                    self._add_app(self.by_id[ident])
            self.title.setText(_("Pinned") + " · " + _("All applications"))
            pinned = set(self.pinned_ids)
            for a in self.apps:
                if a["id"] not in pinned:
                    self._add_app(a)
            return
        self.title.setText(_("Results"))
        for label, page in apps_core.search_settings(q):
            it = QListWidgetItem(QIcon.fromTheme("preferences-system"), _("Settings") + " › " + _(label))
            it.setData(Qt.UserRole, ("settings", page))
            self.list.addItem(it)
        for a in apps_core.search(self.apps, q):
            self._add_app(a)
        for f in apps_core.find_files(q):
            it = QListWidgetItem(QIcon.fromTheme("text-x-generic"), os.path.basename(f) + "   —   " + os.path.dirname(f).replace(os.path.expanduser("~"), "~"))
            it.setData(Qt.UserRole, ("file", f))
            self.list.addItem(it)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _add_app(self, a: dict):
        it = QListWidgetItem(QIcon.fromTheme(a["icon"], QIcon.fromTheme("application-x-executable")), a["name"])
        it.setData(Qt.UserRole, ("app", a["id"]))
        if a["comment"]:
            it.setToolTip(a["comment"])
        self.list.addItem(it)

    def open_first(self):
        if self.list.count():
            self.activate(self.list.currentItem() or self.list.item(0))

    def activate(self, item: QListWidgetItem):
        kind, val = item.data(Qt.UserRole)
        if kind == "app":
            launch_app(self.by_id[val])
        elif kind == "file":
            launch(["xdg-open", val])
        elif kind == "settings":
            launch(["novara-settings", "--page", val])
        self.close()

    def open_settings(self, page: str):
        launch(["novara-settings"] + (["--page", page] if page else []))
        self.close()


def power_menu(parent: QWidget, anchor: QWidget) -> None:
    menu = QMenu(parent)
    for label, action in ((_("Lock"), "lock"), (_("Log out"), "logout"), (_("Restart"), "reboot"), (_("Shut down"), "poweroff")):
        menu.addAction(label, lambda a=action: do_power(parent, a))
    menu.exec_(anchor.mapToGlobal(anchor.rect().topLeft()))


def do_power(parent: QWidget, action: str) -> None:
    from PyQt5.QtWidgets import QMessageBox
    if action == "lock":
        launch(["loginctl", "lock-session"])
        parent.close()
        return
    if QMessageBox.question(parent, "Novara", _("Do you really want to continue?")) != QMessageBox.Yes:
        return
    parent.close()
    res = controls.run_action(action)
    if not res.ok:
        base_ui.notify("warning", "Novara", res.error)


# ---------------------------------------------------------------- Centre de contrôle
class Tile(QPushButton):
    """Tuile à bascule : fond discret au repos, accent du thème quand elle est active."""
    def __init__(self, label: str, available: bool | None, on: bool):
        super().__init__(label)
        self.setCheckable(True)
        self.setChecked(bool(on))
        self.setMinimumHeight(58)
        if available is None:
            self.setEnabled(False)
            self.setToolTip(_("Not available on this computer"))


app_label = base_ui.app_label


class NotifRow(QWidget):
    """Une notification de l'historique : clic = ouvre l'application d'origine ; × = suppression définitive."""

    def __init__(self, e: dict, on_open, on_delete):
        super().__init__()
        self.e, self.on_open = e, on_open
        h = QHBoxLayout(self)
        h.setContentsMargins(4, 4, 2, 4)
        h.setSpacing(10)
        self.setMinimumHeight(48)
        dot = QLabel("●")
        dot.setStyleSheet(f"color: {notify_core.LEVELS[e['level']]['color']}; font-size: 10px;")
        dot.setFixedWidth(12)
        dot.setAlignment(Qt.AlignTop | Qt.AlignHCenter)
        hhmm = time.strftime("%H:%M", time.localtime(e.get("ts", 0)))
        title = e["title"] + (f"  ×{e['count']}" if e.get("count", 1) > 1 else "")
        self.lab = QLabel(f"<span style='color:rgba(246,233,240,140);font-size:11px'>{app_label(e.get('app', ''))} · {hhmm}</span><br>"
                          f"<b>{title}</b><br><span style='color:rgba(246,233,240,170)'>{e.get('body', '')[:64]}</span>")
        self.lab.setTextFormat(Qt.RichText)
        x = QPushButton("×")
        x.setObjectName("flat")
        x.setFixedSize(30, 30)
        x.setStyleSheet("font-size: 18px; padding: 0px; margin: 0px; min-width: 0px;")
        x.setToolTip(_("Delete"))
        x.clicked.connect(lambda: on_delete(e["id"]))
        h.addWidget(dot, 0, Qt.AlignTop)
        h.addWidget(self.lab, 1)
        h.addWidget(x, 0, Qt.AlignTop)

    def mousePressEvent(self, ev):
        self.on_open(self.e)


def round_button(kind: str, tip: str, fn) -> QPushButton:
    """Bouton rond à icône vectorielle Novara (voir vicons.py), animée au survol."""
    b = vicons.IconButton(kind, tip, 18, 3)
    b.setObjectName("round")
    b.setFixedSize(38, 38)
    b.clicked.connect(fn)
    return b


class QuickSettings(GlassPopup):
    """Centre de contrôle : en-tête, 4 tuiles, son/luminosité, profil, carte Notifications (voir docs/DESIGN.md)."""

    def __init__(self):
        avail = QApplication.primaryScreen().availableGeometry().height()
        super().__init__((384, min(668, max(520, avail - 24))))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(20, 18, 20, 16)
        lay.setSpacing(12)
        # --- en-tête : utilisateur + date, accès rapides
        head = QHBoxLayout()
        col = QVBoxLayout()
        col.setSpacing(0)
        who = QLabel(f"<b style='font-size:15px'>{sysinfo_user()}</b>")
        day = time.strftime("%A %d %B")
        when = QLabel(day[:1].upper() + day[1:])
        when.setObjectName("muted")
        col.addWidget(who)
        col.addWidget(when)
        head.addLayout(col, 1)
        head.addWidget(round_button("gear", _("Settings"), lambda: (launch(["novara-settings"]), self.close())))
        head.addWidget(round_button("lock", _("Lock"), lambda: do_power(self, "lock")))
        self.pw = round_button("power", _("Power"), lambda: power_menu(self, self.pw))
        head.addWidget(self.pw)
        lay.addLayout(head)
        # --- tuiles
        grid = QGridLayout()
        grid.setSpacing(8)
        wifi, bt = quick_core.wifi_enabled(), quick_core.bluetooth_enabled()
        ssid = quick_core.wifi_ssid() if wifi else ""
        self.t_wifi = Tile("Wi-Fi" + (f"\n{ssid}" if ssid else ""), wifi, bool(wifi))
        self.t_bt = Tile("Bluetooth", bt, bool(bt))
        self.t_dnd = Tile(_("Do not disturb"), True, quick_core.dnd_enabled())
        self.t_night = Tile(_("Night light"), True, quick_core.night_light_enabled())
        self.t_wifi.clicked.connect(lambda on: self.report(quick_core.set_wifi(on)))
        self.t_bt.clicked.connect(lambda on: self.report(quick_core.set_bluetooth(on)))
        self.t_dnd.clicked.connect(lambda on: quick_core.set_dnd(on))
        self.t_night.clicked.connect(lambda on: self.report(quick_core.set_night_light(on)))
        for i, w in enumerate((self.t_wifi, self.t_bt, self.t_dnd, self.t_night)):
            grid.addWidget(w, i // 2, i % 2)
        lay.addLayout(grid)
        # --- son et luminosité
        vol = quick_core.volume()
        self.s_vol = QSlider(Qt.Horizontal)
        self.s_vol.setRange(0, 100)
        self.mute = vicons.IconButton("volume", _("Mute"), 20, 3)
        self.mute.setObjectName("flat")
        self.mute.setFixedWidth(40)
        if vol:
            self.s_vol.setValue(vol[0])
            self.mute.set_kind("mute" if vol[1] else "volume")
            self.s_vol.valueChanged.connect(lambda v: quick_core.set_volume(v))
            self.mute.clicked.connect(lambda: (quick_core.toggle_mute(), self.mute.set_kind("volume" if self.mute.kind == "mute" else "mute")))
        else:
            self.s_vol.setEnabled(False)
            self.mute.setEnabled(False)
        row = QHBoxLayout()
        row.addWidget(self.mute)
        row.addWidget(self.s_vol)
        lay.addLayout(row)
        br = quick_core.brightness()
        self.s_br = QSlider(Qt.Horizontal)
        self.s_br.setRange(5, 100)
        icon = QLabel()
        icon.setPixmap(vicons.pixmap("sun", "#f6e9f0", 40))
        icon.setScaledContents(True)
        icon.setFixedSize(20, 20)
        icon.setContentsMargins(0, 0, 0, 0)
        if br is not None:
            self.s_br.setValue(br)
            self.s_br.valueChanged.connect(lambda v: quick_core.set_brightness(v))
        else:
            self.s_br.setEnabled(False)
            self.s_br.setToolTip(_("Not available on this computer"))
        row2 = QHBoxLayout()
        row2.addWidget(icon)
        row2.addWidget(self.s_br)
        lay.addLayout(row2)
        # --- profil de performance (3 choix, un seul actif)
        prow = QHBoxLayout()
        prow.setSpacing(6)
        self.prof_btns = {}
        cur = settings.load()["profile"]
        for key in ("performance", "balanced", "economy"):
            b = QPushButton(_(base_ui.PROFILE_NAMES[key]))
            b.setCheckable(True)
            b.setChecked(key == cur)
            b.setStyleSheet("text-align: center;")
            b.clicked.connect(lambda _c=False, k=key: self.set_profile(k))
            self.prof_btns[key] = b
            prow.addWidget(b)
        lay.addLayout(prow)
        self.info = QLabel("")
        self.info.setObjectName("muted")
        self.info.setWordWrap(True)
        bat = quick_core.battery()
        if bat:
            self.info.setText(_("Battery: {pct} % ({state})").format(pct=bat[0], state=bat[1]))
        lay.addWidget(self.info)
        # --- notifications
        nh = QHBoxLayout()
        self.n_title = QLabel("")
        self.btn_clear = QPushButton(_("Clear all"))
        self.btn_clear.setObjectName("flat")
        self.n_ask = QLabel(_("Clear all notifications?"))
        self.btn_yes = QPushButton(_("Yes, clear"))
        self.btn_no = QPushButton(_("Cancel"))
        for w in (self.n_ask, self.btn_yes, self.btn_no):
            w.setVisible(False)
        self.btn_clear.clicked.connect(lambda: self.ask_clear(True))
        self.btn_no.clicked.connect(lambda: self.ask_clear(False))
        self.btn_yes.clicked.connect(self.do_clear)
        nh.addWidget(self.n_title, 1)
        for w in (self.n_ask, self.btn_yes, self.btn_no, self.btn_clear):
            nh.addWidget(w)
        lay.addLayout(nh)
        self.n_list = QListWidget()
        self.n_list.setMinimumHeight(150)
        self.n_list.setFocusPolicy(Qt.NoFocus)
        lay.addWidget(self.n_list, 1)
        manage = QPushButton(_("Manage notifications…"))
        manage.setObjectName("flat")
        manage.clicked.connect(lambda: (launch(["novara-notifications"]), self.close()))
        lay.addWidget(manage)
        self.n_watch = QFileSystemWatcher([notify_core.state_dir()] if os.path.isdir(notify_core.state_dir()) else [], self)
        self.n_watch.directoryChanged.connect(lambda *_: self.refresh_notifs())     # mise à jour instantanée du compteur et de la liste
        self.refresh_notifs()
        self.place("right")

    def report(self, res):
        if not res.ok:
            self.info.setText(res.error)

    def refresh_notifs(self):
        entries = list(reversed(notify_core.load_history(limit=100)))
        self.n_title.setText(f"<b>{_('Notifications')}</b>" + (f"  ({len(entries)})" if entries else ""))
        self.btn_clear.setVisible(bool(entries) and not self.btn_yes.isVisible())
        self.n_list.clear()
        if not entries:
            it = QListWidgetItem(_("No notifications"))
            it.setFlags(Qt.NoItemFlags)
            self.n_list.addItem(it)
            return
        for e in entries:
            it = QListWidgetItem()
            row = NotifRow(e, self.open_notif, self.delete_notif)
            it.setSizeHint(QSize(0, 62))
            self.n_list.addItem(it)
            self.n_list.setItemWidget(it, row)

    def open_notif(self, e):
        if notify_core.open_app(e.get("app", "")):
            self.close()

    def delete_notif(self, entry_id):
        notify_core.delete(entry_id)
        self.refresh_notifs()

    def ask_clear(self, on: bool):
        for w in (self.n_ask, self.btn_yes, self.btn_no):
            w.setVisible(on)
        self.btn_clear.setVisible(not on and notify_core.count() > 0)

    def do_clear(self):
        notify_core.clear_history()
        self.ask_clear(False)
        self.refresh_notifs()

    def set_profile(self, key: str):
        conf = settings.load()
        conf["profile"] = key
        settings.save(conf)
        for k, b in self.prof_btns.items():
            b.setChecked(k == key)
        for r in themes.apply_profile(key, conf["animations"], conf["blur"]):
            if not r.ok:
                self.info.setText(r.error)
                break


def sysinfo_user() -> str:
    import pwd
    try:
        pw = pwd.getpwuid(os.getuid())
        return (pw.pw_gecos.split(",")[0] or pw.pw_name)
    except KeyError:
        return os.environ.get("USER", "Novara")


# ---------------------------------------------------------------- Paramètres Novara (hub)
class InfoPage(QWidget):
    """Page simple : titre, texte et boutons d'action réels."""
    def __init__(self, title: str, text: str = "", buttons: list[tuple[str, callable]] | None = None):
        super().__init__()
        lay = QVBoxLayout(self)
        h = QLabel(f"<h2>{title}</h2>")
        lay.addWidget(h)
        self.text = QLabel(text)
        self.text.setWordWrap(True)
        self.text.setTextInteractionFlags(Qt.TextSelectableByMouse)
        lay.addWidget(self.text)
        for label, fn in buttons or []:
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, f=fn: f())
            lay.addWidget(b, 0, Qt.AlignLeft)
        lay.addStretch(1)


def about_text() -> str:
    info = sysinfo.collect()
    build = ""
    try:
        import json
        with open("/usr/share/novara/build-info.json", encoding="utf-8") as fh:
            bi = json.load(fh)
        build = f"{bi.get('build', '?')}  ·  {bi.get('date', '')}"
    except (OSError, ValueError):
        build = _("unknown")
    gpus = ", ".join(info["graphics"]) or _("not detected")
    return (
        f"<p><b>{_('Operating system')}</b><br>Novara OS Belgrade {__version__} Beta<br>{_('Build')} {build}</p>"
        f"<p><b>{_('Kernel')}</b><br>{info['kernel']} ({info['arch']})</p>"
        f"<p><b>{_('Processor')}</b><br>{info['cpu']} ({info['threads']} {_('threads')})</p>"
        f"<p><b>{_('Memory')}</b><br>{sysinfo.human_size(info['ram_total'])} ({sysinfo.human_size(info['ram_total'] - info['ram_available'])} {_('in use')})</p>"
        f"<p><b>{_('Storage')}</b><br>{sysinfo.human_size(info['disk_used'])} / {sysinfo.human_size(info['disk_total'])}</p>"
        f"<p><b>{_('Graphics')}</b><br>{gpus}</p>"
        f"<p><b>{_('Credits')}</b><br>Novara Développement Team</p>"
    )


class AboutPage(QWidget):
    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        top = QHBoxLayout()
        logo = QLabel()
        from PyQt5.QtGui import QPixmap
        pm = QPixmap("/usr/share/novara/branding/novara-wordmark.svg")
        if pm.isNull():
            logo.setText("<h1>Novara OS</h1>")
        else:
            logo.setPixmap(pm.scaledToWidth(260, Qt.SmoothTransformation))
        top.addWidget(logo)
        top.addStretch(1)
        lay.addLayout(top)
        self.body = QLabel(_("Loading…"))
        self.body.setTextFormat(Qt.RichText)
        self.body.setWordWrap(True)
        self.body.setTextInteractionFlags(Qt.TextSelectableByMouse)
        sc = QScrollArea()
        sc.setWidgetResizable(True)
        sc.setFrameShape(QFrame.NoFrame)
        sc.setWidget(self.body)
        lay.addWidget(sc, 1)
        QTimer.singleShot(50, lambda: self.body.setText(about_text()))


def open_cmd(*cmd: str):
    return lambda: launch(list(cmd))


def action_btn(name: str):
    def run():
        res = controls.run_action(name)
        if not res.ok:
            base_ui.notify("warning", "Novara", res.error)
    return run


class AccessibilityPage(QWidget):
    CURSORS = (24, 32, 48, 64)

    def __init__(self):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.addWidget(QLabel(f"<h2>{_('Accessibility')}</h2>"))
        lay.addWidget(QLabel(_("Cursor size")))
        self.cursor = QComboBox()
        for c in self.CURSORS:
            self.cursor.addItem(str(c), c)
        lay.addWidget(self.cursor)
        lay.addWidget(QLabel(_("Text scale")))
        self.scale = QComboBox()
        for pct in (100, 115, 130, 150):
            self.scale.addItem(f"{pct} %", pct)
        lay.addWidget(self.scale)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        apply = QPushButton(_("Apply"))
        apply.clicked.connect(self.apply)
        lay.addWidget(apply, 0, Qt.AlignLeft)
        note = QLabel(_("The on-screen keyboard is off by default. It can be turned on from the Accessibility menu of the login and lock screens."))
        note.setWordWrap(True)
        note.setObjectName("muted")
        lay.addWidget(note)
        lay.addWidget(self.status)
        lay.addStretch(1)

    def apply(self):
        from .runner import run
        size, pct = self.cursor.currentData(), self.scale.currentData()
        r1 = run(["kwriteconfig5", "--file", "kcminputrc", "--group", "Mouse", "--key", "cursorSize", str(size)], timeout=5)
        r2 = run(["kwriteconfig5", "--file", "kcmfonts", "--group", "General", "--key", "forceFontDPI", str(int(96 * pct / 100))], timeout=5)
        self.status.setText(_("Saved. Log out and back in to apply.") if r1.ok and r2.ok else (r1.error or r2.error))


class SettingsHub(base_ui.Base):
    """Paramètres Novara : barre latérale + recherche + pages. Les pages d'apparence, barre des tâches, performances et
    langue embarquent les vrais réglages (ui.Settings) ; les autres appellent les vrais outils système."""

    def __init__(self, page: str = ""):
        super().__init__("Novara", (980, 640))
        self.layout().itemAt(0).widget().hide()   # le titre générique est remplacé par la barre latérale
        body = QHBoxLayout()
        side = QVBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText(_("Search settings"))
        self.search.textChanged.connect(self.filter)
        side.addWidget(self.search)
        self.nav = QListWidget()
        self.nav.setFixedWidth(230)
        self.nav.setIconSize(QSize(22, 22))
        side.addWidget(self.nav, 1)
        body.addLayout(side)
        self.stack = QStackedWidget()
        body.addWidget(self.stack, 1)
        self.root.addLayout(body, 1)
        self.keys: list[str] = []
        self.labels: list[str] = []
        self.build()
        self.nav.currentRowChanged.connect(self.show_page)
        self.go(page or "network")

    def _embed(self, tab: int):
        w = base_ui.Settings()
        w.layout().itemAt(0).widget().hide()
        w.tabs.setCurrentIndex(tab)
        w.tabs.tabBar().hide()
        return w

    def add(self, key: str, label: str, icon: str, widget: QWidget, keywords: str = ""):
        self.keys.append(key)
        self.labels.append((label + " " + keywords).casefold())
        it = QListWidgetItem(QIcon.fromTheme(icon, QIcon.fromTheme("preferences-system")), label)
        self.nav.addItem(it)
        self.stack.addWidget(widget)

    def build(self):
        net = InfoPage(_("Network"), _("Wi-Fi and wired connections are managed by NetworkManager."),
                       [(_("Turn Wi-Fi on"), action_btn("wifi_on")), (_("Turn Wi-Fi off"), action_btn("wifi_off")), (_("Network settings…"), action_btn("open_network"))])
        self.add("network", _("Network"), "network-wireless", net, "wifi internet ethernet")
        self.add("bluetooth", _("Bluetooth"), "preferences-system-bluetooth", InfoPage(_("Bluetooth"), "", [
            (_("Enable"), action_btn("bluetooth_on")), (_("Disable"), action_btn("bluetooth_off")), (_("Settings…"), action_btn("open_bluetooth"))]), "bluetooth")
        self.add("appearance", _("Appearance"), "preferences-desktop-theme", self._embed(0), "theme couleurs transparence fond")
        self.add("taskbar", _("Taskbar"), "preferences-desktop-display", self._embed(3), "barre tâches épingles")
        self.add("display", _("Display"), "video-display", InfoPage(_("Display"), "", [
            (_("Display settings…"), action_btn("open_display")), (_("Brightness +"), action_btn("brightness_up")), (_("Brightness −"), action_btn("brightness_down"))]), "écran résolution luminosité")
        self.add("sound", _("Sound"), "audio-volume-high", InfoPage(_("Sound"), "", [
            (_("Volume +"), action_btn("volume_up")), (_("Volume −"), action_btn("volume_down")), (_("Mute"), action_btn("volume_mute")), (_("Settings…"), action_btn("open_audio"))]), "audio volume")
        self.add("power", _("Power"), "battery", InfoPage(_("Power"), "", [(_("Energy…"), action_btn("open_power"))]), "batterie énergie veille")
        self.add("performance", _("Performance"), "utilities-system-monitor", self._embed(1), "profil économie performance")
        self.add("notifications", _("Notifications"), "preferences-system-notifications", InfoPage(_("Notifications"), "", [
            (_("Novara notifications"), open_cmd("novara-notifications")), (_("Notifications…"), action_btn("open_notifications"))]), "ne pas déranger")
        self.add("accounts", _("Accounts"), "system-users", InfoPage(_("Accounts"), _("Create accounts, change profile photos and passwords."), [(_("User Manager"), open_cmd("novara-users"))]), "utilisateur photo mot de passe")
        self.add("apps", _("Applications"), "applications-other", InfoPage(_("Applications"), "", [(_("Novara Store"), open_cmd("novara-store")), (_("Files"), open_cmd("novara-files"))]), "installer logiciels store")
        self.add("language", _("Language"), "preferences-desktop-locale", self._embed(2), "langue clavier heure")
        self.add("accessibility", _("Accessibility"), "preferences-desktop-accessibility", AccessibilityPage(), "clavier visuel texte curseur")
        self.add("security", _("Privacy and security"), "security-high", InfoPage(_("Privacy and security"), _("Firewall, updates and system checks."), [(_("Novara Security"), open_cmd("novara-security")), (_("Recovery"), open_cmd("novara-recovery"))]), "pare-feu sécurité confidentialité")
        self.add("update", _("Updates"), "system-software-update", InfoPage(_("Updates"), _("Novara updates and system updates are signed and can be undone."), [(_("Open Novara Update"), open_cmd("novara-updater"))]), "mise à jour update")
        self.add("about", _("About"), "help-about", AboutPage(), "informations ordinateur ram crédits")

    def show_page(self, idx: int):
        """Changement de page avec un fondu court (désactivé si les animations sont coupées)."""
        self.stack.setCurrentIndex(idx)
        if not settings.load().get("animations", True) or idx < 0:
            return
        from PyQt5.QtWidgets import QGraphicsOpacityEffect
        w = self.stack.currentWidget()
        eff = QGraphicsOpacityEffect(w)
        w.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", w)
        anim.setDuration(170); anim.setStartValue(0.0); anim.setEndValue(1.0)
        anim.finished.connect(lambda: w.setGraphicsEffect(None))
        anim.start(QPropertyAnimation.DeleteWhenStopped)
        self._page_anim = anim

    def go(self, key: str):
        if key in self.keys:
            self.nav.setCurrentRow(self.keys.index(key))

    def filter(self, text: str):
        q = text.strip().casefold()
        first = None
        for i, lab in enumerate(self.labels):
            hide = bool(q) and q not in lab
            self.nav.item(i).setHidden(hide)
            if not hide and first is None:
                first = i
        if first is not None and q:
            self.nav.setCurrentRow(first)


# ---------------------------------------------------------------- point d'entrée
def create(name: str, argv: list[str]):
    if name == "settings":
        page = argv[argv.index("--page") + 1] if "--page" in argv and argv.index("--page") + 1 < len(argv) else ""
        return SettingsHub(page)
    pidfile = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), f"novara-{name}.pid")
    try:
        old = int(open(pidfile).read())
        os.kill(old, 0)
        os.kill(old, signal.SIGTERM)    # déjà ouvert : le lanceur sert de bascule
        os.unlink(pidfile)
        return None
    except (OSError, ValueError):
        pass
    with open(pidfile, "w") as fh:
        fh.write(str(os.getpid()))
    win = StartMenu() if name == "menu" else QuickSettings()
    win.setWindowTitle("Menu Démarrer Novara" if name == "menu" else "Réglages rapides Novara")
    win.destroyed.connect(lambda *_: os.path.exists(pidfile) and os.unlink(pidfile))
    return win
