"""Section « Barre des tâches » des Réglages : trois dispositions avec aperçu, sélection simple, application immédiate,
réglages propres à chaque disposition. Changer de disposition ne perd ni les applications épinglées ni les réglages."""

from __future__ import annotations

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QPushButton,
                             QSizePolicy, QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from . import settings, taskbar
from .i18n import _

STYLES = settings.TASKBAR_STYLES
ACCENT = QColor("#c01445")


def style_title(style: str) -> str:
    return {"capsules": _("Four floating capsules"), "single": _("One floating bar"), "bar": _("Right-aligned bar")}[style]


def style_desc(style: str) -> str:
    return {"capsules": _("The Novara design: Start, applications, system and information in four separate capsules."),
            "single": _("Everything in a single rounded bar that floats above the screen edge."),
            "bar": _("ChromeOS style: a compact floating bar on the right with your applications and system indicators together.")}[style]


# Proportions réelles de novara-layout.js (écran de référence 1366 x 768, capsule = largeur annoncée, espace flottant P = 10)
REF_W, REF_H, REF_P = 1366.0, 768.0, 10.0
REF_BAR_NOV, REF_BAR_APPS, REF_BAR_SYS, REF_BAR_INFO = 2 * 54.0 + 16, 6 * 54.0 + 16, 170.0, 200.0   # barre alignée à droite (mêmes valeurs que novara-layout.js)
REF_CAPS = (304.0, 8 * 54.0 + 40.0, 214.0, 226.0)       # Novara, Applications (8 emplacements), Système, Informations


class LayoutCard(QWidget):
    """Carte cliquable : aperçu dessiné à l'échelle réelle de la disposition (logo, recherche, applications, plateau, horloge)."""

    clicked = pyqtSignal(str)

    def __init__(self, style: str):
        super().__init__()
        self.style, self.selected, self.position, self.arrange, self.height_px = style, False, "bottom", "spread", 48
        self.hover = False
        self.setMinimumSize(210, 214)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(214)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setToolTip(style_desc(style))
        self.setAccessibleName(style_title(style))

    def set_state(self, selected: bool, position: str, arrange: str, height: int = 48) -> None:
        self.selected, self.position, self.arrange, self.height_px = selected, position, arrange, height
        self.update()

    def enterEvent(self, _e):
        self.hover = True
        self.update()

    def leaveEvent(self, _e):
        self.hover = False
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.style)

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_Space):
            self.clicked.emit(self.style)

    def _capsule(self, p: QPainter, r: QRectF, kind: str, s: float, left: bool = False) -> None:
        """Contenu d'une capsule à l'échelle s : logo (anneau + point), pastille de recherche, icônes d'applications, plateau, horloge."""
        ink, accent = QColor(255, 255, 255, 215), QColor("#e0245e")
        cy, u = r.center().y(), max(2.0, r.height() * 0.46)
        x = r.left() + r.height() * 0.45
        p.setBrush(Qt.NoBrush)
        if kind == "novara":
            p.setPen(QPen(accent, max(1.0, u * 0.17)))
            p.drawEllipse(QRectF(x, cy - u / 2, u, u))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#ff8a3d"))
            p.drawEllipse(QRectF(x + u * 0.72, cy - u * 0.62, u * 0.26, u * 0.26))
            pill = QRectF(x + u * 1.6, cy - u * 0.5, r.right() - x - u * 2.1, u)
            if pill.width() > u * 2:
                p.setBrush(QColor(255, 255, 255, 40))
                p.drawRoundedRect(pill, u / 2, u / 2)
                p.setBrush(QColor(255, 255, 255, 120))
                p.drawRoundedRect(QRectF(pill.left() + u * 0.4, cy - u * 0.09, pill.width() * 0.45, u * 0.18), u * 0.09, u * 0.09)
        elif kind == "apps":
            cols = [QColor("#e0245e"), QColor("#ff8a3d"), QColor("#8e44ad"), QColor("#d9a0c0"), QColor("#c01445"), QColor("#a05fd0")]
            n = max(1, int((r.width() - u) // (u * 1.45)))
            shown = min(n, 6 if left else 8)               # barre unique / droite : les applications se suivent depuis la gauche, comme dans la vraie barre
            x0 = r.left() + u * 0.2 if left else r.center().x() - shown * u * 1.45 / 2 + u * 0.2
            p.setPen(Qt.NoPen)
            for i in range(shown):
                p.setBrush(cols[i % len(cols)])
                p.drawRoundedRect(QRectF(x0 + i * u * 1.45, cy - u / 2, u, u), u * 0.28, u * 0.28)
                if i == 0:
                    p.setBrush(accent)
                    p.drawRoundedRect(QRectF(x0 + u * 0.3, cy + u * 0.62, u * 0.4, max(1.0, u * 0.12)), 1, 1)
        elif kind == "system":
            p.setPen(Qt.NoPen)
            p.setBrush(ink)
            for i in range(4):
                p.drawEllipse(QRectF(x + i * u * 1.5, cy - u * 0.28, u * 0.56, u * 0.56))
            p.setPen(QPen(ink, max(1.0, u * 0.12)))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(QRectF(r.right() - r.height() * 0.45 - u * 1.2, cy - u * 0.28, u * 1.0, u * 0.56), 1, 1)
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(ink)
            p.drawRoundedRect(QRectF(r.right() - r.height() * 0.45 - u * 3.2, cy - u * 0.42, u * 2.5, max(1.2, u * 0.22)), 1, 1)
            p.setBrush(QColor(255, 255, 255, 140))
            p.drawRoundedRect(QRectF(r.right() - r.height() * 0.45 - u * 3.2, cy + u * 0.1, u * 2.5, max(1.2, u * 0.16)), 1, 1)
            p.setBrush(QColor("white"))
            p.drawEllipse(QRectF(x, cy - u * 0.12, u * 0.6, u * 0.6))
            p.setBrush(accent)
            p.drawEllipse(QRectF(x + u * 0.95, cy - u * 0.28, u * 0.76, u * 0.76))

    def draw_preview(self, p: QPainter, r: QRectF) -> None:
        clip = QPainterPath()
        clip.addRoundedRect(r, 12, 12)
        p.save()
        p.setClipPath(clip)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor("#7a1a3e"))
        g.setColorAt(0.55, QColor("#3b1250"))
        g.setColorAt(1, QColor("#1c0a2e"))
        p.fillRect(r, g)
        s = r.width() / REF_W
        h = max(11.0, self.height_px * s * 1.25)                      # hauteur de capsule à l'échelle réelle
        pad = REF_P * s
        bar, rim = QColor(26, 8, 24, 232), QColor(255, 255, 255, 38)
        y = r.bottom() - h - pad if self.position == "bottom" else r.top() + pad
        p.setPen(Qt.NoPen)

        def block(x, w, kind, rounded=True):
            rect = QRectF(x, y, w, h)
            p.setBrush(bar)
            p.setPen(QPen(rim, 0.8))
            p.drawRoundedRect(rect, h / 2 if rounded else 0, h / 2 if rounded else 0)
            p.setPen(Qt.NoPen)
            self._capsule(p, rect, kind, s)

        if self.style == "capsules":
            ws = [w * s for w in REF_CAPS]
            gap = 2 * pad
            if self.arrange == "center":
                x = r.center().x() - (sum(ws) + 3 * gap) / 2
                for w, k in zip(ws, ("novara", "apps", "system", "info")):
                    block(x, w, k)
                    x += w + gap
            else:
                block(r.left() + pad, ws[0], "novara")
                block(r.right() - pad - ws[3], ws[3], "info")
                block(r.right() - pad - ws[3] - gap - ws[2], ws[2], "system")
                block(r.center().x() - ws[1] / 2, ws[1], "apps")
        elif self.style == "single":
            w = min(r.width() - 2 * pad, 1400 * s)
            rect = QRectF(r.center().x() - w / 2, y, w, h)
            p.setBrush(bar)
            p.setPen(QPen(rim, 0.8))
            p.drawRoundedRect(rect, h / 2, h / 2)
            p.setPen(Qt.NoPen)
            for kind, x0, x1 in (("novara", 0.0, 0.2), ("apps", 0.21, 0.6), ("system", 0.76, 0.9), ("info", 0.9, 1.0)):
                self._capsule(p, QRectF(rect.left() + w * x0, y, w * (x1 - x0), h), kind, s, left=True)
        else:
            parts = [(REF_BAR_NOV, "novara"), (REF_BAR_APPS, "apps"), (REF_BAR_SYS, "system"), (REF_BAR_INFO, "info")]
            w = sum(x for x, _k in parts) * s
            rect = QRectF(r.right() - pad - w, y, w, h)                 # compacte, flottante, alignée à droite
            p.setBrush(bar)
            p.setPen(QPen(rim, 0.8))
            p.drawRoundedRect(rect, h / 2, h / 2)
            p.setPen(Qt.NoPen)
            x = rect.left()
            for wd, kind in parts:
                self._capsule(p, QRectF(x, y, wd * s, h), kind, s, left=True)
                x += wd * s
        p.restore()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        card = QRectF(1.5, 1.5, self.width() - 3, self.height() - 3)
        p.setBrush(QColor(255, 255, 255, 30 if self.selected else (22 if self.hover else 13)))
        p.setPen(QPen(ACCENT if self.selected else QColor(255, 255, 255, 60 if self.hover else 36), 2 if self.selected else 1))
        p.drawRoundedRect(card, 18, 18)
        self.draw_preview(p, QRectF(10, 10, self.width() - 20, 112))
        f = p.font()
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#f6e9f0"))
        p.drawText(QRectF(14, 130, self.width() - 52, 22), Qt.AlignLeft | Qt.AlignVCenter, style_title(self.style))
        f.setBold(False)
        f.setPointSizeF(max(7.5, f.pointSizeF() - 1.5))
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 160))
        p.drawText(QRectF(14, 154, self.width() - 28, 54), Qt.AlignLeft | Qt.AlignTop | Qt.TextWordWrap, style_desc(self.style))
        if self.selected:                                     # pastille de sélection (dessinée, sans emoji)
            c = QRectF(self.width() - 36, 130, 22, 22)
            p.setPen(Qt.NoPen)
            p.setBrush(ACCENT)
            p.drawEllipse(c)
            pen = QPen(QColor("white"), 2.2)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            p.drawPolyline(*[QPointF(c.left() + a, c.top() + b) for a, b in ((5.5, 11.5), (9.5, 15.5), (16.5, 6.5))])

    def preview_pixmap(self) -> QPixmap:
        pm = QPixmap(self.size())
        pm.fill(Qt.transparent)
        self.render(pm)
        return pm


class TaskbarPanel(QWidget):
    """`background(fn, callback, *args)` : exécuteur d'arrière-plan de la fenêtre (même signature que Base.background)."""

    applied = pyqtSignal(object)

    def __init__(self, conf: dict, background):
        super().__init__()
        self.background = background
        self.conf = conf
        tb = conf["taskbar"]
        self.style = tb["style"]
        self.styles = {k: dict(v) for k, v in tb["styles"].items()}
        self._busy, self._pending = False, False
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(450)
        self.timer.timeout.connect(self.apply_now)

        root = QVBoxLayout(self)
        intro = QLabel(_("Choose the look of the taskbar. Your choice applies immediately; your applications and settings are kept."))
        intro.setWordWrap(True)
        intro.setObjectName("muted")
        root.addWidget(intro)
        row = QHBoxLayout()
        self.cards: dict[str, LayoutCard] = {}
        for s in STYLES:
            c = LayoutCard(s)
            c.clicked.connect(self.select)
            self.cards[s] = c
            row.addWidget(c)
        row.setSpacing(12)
        root.addLayout(row)
        root.addSpacing(10)

        # --- réglages propres à chaque disposition
        self.stack = QStackedWidget()
        self.w: dict[str, dict] = {}
        for s in STYLES:
            page, form, d = QWidget(), None, {}
            form = QFormLayout(page)
            cur = self.styles[s]
            d["height"] = QSlider(Qt.Horizontal)
            d["height"].setRange(40, 64)
            d["height"].setValue(cur["height"])
            form.addRow(_("Size"), d["height"])
            if s == "capsules":
                d["arrange"] = QComboBox()
                d["arrange"].addItem(_("Spread across the width"), "spread")
                d["arrange"].addItem(_("Grouped in the centre"), "center")
                d["arrange"].setCurrentIndex(settings.TASKBAR_ARRANGE.index(cur["arrange"]))
                form.addRow(_("Capsule layout"), d["arrange"])
                d["slots"] = QSpinBox()
                d["slots"].setRange(3, 14)
                d["slots"].setValue(cur["slots"])
                form.addRow(_("Application slots"), d["slots"])
            d["search_label"] = QCheckBox(_("Show the Search label"))
            d["search_label"].setChecked(cur["search_label"])
            d["show_date"] = QCheckBox(_("Show the date next to the time"))
            d["show_date"].setChecked(cur["show_date"])
            form.addRow(d["search_label"])
            form.addRow(d["show_date"])
            self.w[s] = d
            self.stack.addWidget(page)
        root.addWidget(self.stack)

        # --- réglages communs à toutes les dispositions
        common = QFormLayout()
        self.pos = QComboBox()
        self.pos.addItem(_("Bottom"), "bottom")
        self.pos.addItem(_("Top"), "top")
        self.pos.setCurrentIndex(settings.TASKBAR_POSITION.index(tb["position"]))
        self.hide = QCheckBox(_("Hide automatically"))
        self.hide.setChecked(tb["hiding"] == "autohide")
        self.opacity = QComboBox()
        for key, label in (("adaptive", "Adaptive"), ("translucent", "Translucent"), ("opaque", "Opaque")):
            self.opacity.addItem(_(label), key)
        self.opacity.setCurrentIndex(settings.TASKBAR_OPACITY.index(tb["opacity"]))
        self.tint = QCheckBox(_("Liquid Glass theme: adapt colours to the wallpaper"))
        self.tint.setChecked(conf["adaptive_tint"])
        common.addRow(_("Position"), self.pos)
        common.addRow(self.hide)
        common.addRow(_("Transparency"), self.opacity)
        common.addRow(self.tint)
        root.addLayout(common)

        self.pinned = QListWidget()
        self.pinned.setMaximumHeight(110)
        for d in tb["pinned"]:
            self.pinned.addItem(d)
        pr = QHBoxLayout()
        add, rem = QPushButton(_("Pin an application…")), QPushButton(_("Unpin"))
        add.clicked.connect(self.pin_app)
        rem.clicked.connect(self.unpin)
        pr.addWidget(add)
        pr.addWidget(rem)
        pr.addStretch(1)
        lbl = QLabel(_("Pinned applications"))
        root.addWidget(lbl)
        root.addWidget(self.pinned)
        root.addLayout(pr)
        self.status = QLabel("")
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        root.addStretch(1)

        for s, d in self.w.items():
            for wd in d.values():
                (wd.valueChanged if hasattr(wd, "valueChanged") and not isinstance(wd, QComboBox) else
                 wd.toggled if isinstance(wd, QCheckBox) else wd.currentIndexChanged).connect(self.changed)
        for wd in (self.pos, self.opacity):
            wd.currentIndexChanged.connect(self.changed)
        self.hide.toggled.connect(self.changed)
        self.tint.toggled.connect(self.changed)
        self.refresh_cards()

    # ------------------------------------------------------------------ état
    def refresh_cards(self) -> None:
        pos = self.pos.currentData()
        arr = self.w["capsules"]["arrange"].currentData()
        for s, c in self.cards.items():
            c.set_state(s == self.style, pos, arr, self.w[s]["height"].value())
        self.stack.setCurrentIndex(STYLES.index(self.style))
        for i in range(self.stack.count()):          # la pile prend la hauteur de la page affichée (plus de grand vide sous les pages courtes)
            pg = self.stack.widget(i)
            pg.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred if i == self.stack.currentIndex() else QSizePolicy.Ignored)
        self.stack.adjustSize()

    def select(self, style: str) -> None:
        if style in STYLES and style != self.style:
            self.style = style
            self.refresh_cards()
            self.schedule()

    def sync_from_settings(self) -> None:
        """Après un échec suivi d'une restauration : la sélection suit la disposition réellement en place (sans relancer d'application)."""
        try:
            tb = settings.load()["taskbar"]
        except OSError:
            return
        self._pending = False
        self.timer.stop()
        self.conf = settings.load()
        if tb["style"] in STYLES:
            self.style = tb["style"]
            self.refresh_cards()

    def changed(self, *_a) -> None:
        self.refresh_cards()
        self.schedule()

    def schedule(self) -> None:
        self.timer.start()

    def pin_app(self) -> None:
        have = [self.pinned.item(i).text() for i in range(self.pinned.count())]
        apps = [a for a in taskbar.installed_apps() if a not in have]
        item, ok = QInputDialog.getItem(self, "Novara", _("Application to pin:"), apps, 0, False)
        if ok and item:
            self.pinned.addItem(item)
            self.schedule()

    def unpin(self) -> None:
        self.pinned.takeItem(self.pinned.currentRow())
        self.schedule()

    def value(self) -> dict:
        """Réglages de barre validés (disposition active + réglages de chaque disposition)."""
        styles = {}
        for s in STYLES:
            d, cur = self.w[s], dict(self.styles[s])
            cur["height"] = d["height"].value()
            cur["search_label"] = d["search_label"].isChecked()
            cur["show_date"] = d["show_date"].isChecked()
            if s == "capsules":
                cur["arrange"] = d["arrange"].currentData()
                cur["slots"] = d["slots"].value()
            styles[s] = cur
        tb = dict(self.conf["taskbar"])
        tb.update({"style": self.style, "styles": styles, "position": self.pos.currentData(), "opacity": self.opacity.currentData(),
                   "hiding": "autohide" if self.hide.isChecked() else "none",
                   "pinned": [self.pinned.item(i).text() for i in range(self.pinned.count())]})
        return settings.validate({"taskbar": tb})["taskbar"]

    # ------------------------------------------------------------------ application immédiate
    def apply_now(self) -> None:
        if self._busy:
            self._pending = True
            return
        tb = self.value()
        conf = settings.load()
        conf["taskbar"] = tb
        conf["adaptive_tint"] = self.tint.isChecked()
        self.conf = settings.save(conf)
        self._busy = True
        self.status.setText(_("Applying…"))
        self.background(self._do, self._done, tb)

    @staticmethod
    def _do(tb):
        return taskbar.apply(tb)

    def _done(self, res) -> None:
        self._busy = False
        if isinstance(res, Exception) or not getattr(res, "ok", False):
            err = res if isinstance(res, Exception) else getattr(res, "error", "")
            self.status.setText(_("Error: {err}").format(err=err))
            self.sync_from_settings()          # la disposition réellement affichée (restaurée) redevient la sélection
        else:
            self.status.setText(_("Taskbar updated."))
        self.applied.emit(res)
        if self._pending:
            self._pending = False
            self.apply_now()
