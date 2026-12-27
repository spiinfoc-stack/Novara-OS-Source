"""Section « Barre des tâches » des Réglages : trois dispositions avec aperçu, sélection simple, application immédiate,
réglages propres à chaque disposition. Changer de disposition ne perd ni les applications épinglées ni les réglages."""

from __future__ import annotations

from PyQt5.QtCore import QPointF, QRectF, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap
from PyQt5.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QInputDialog, QLabel, QListWidget, QPushButton,
                             QSlider, QSpinBox, QStackedWidget, QVBoxLayout, QWidget)

from . import settings, taskbar
from .i18n import _

STYLES = settings.TASKBAR_STYLES
ACCENT = QColor("#c01445")


def style_title(style: str) -> str:
    return {"capsules": _("Four floating capsules"), "single": _("One floating bar"), "bar": _("Straight bar (ChromeOS style)")}[style]


def style_desc(style: str) -> str:
    return {"capsules": _("The Novara design: Start, applications, system and information in four separate capsules."),
            "single": _("Everything in a single rounded bar that floats above the screen edge."),
            "bar": _("A classic full-width bar attached to the screen edge.")}[style]


class LayoutCard(QWidget):
    """Carte cliquable avec un aperçu dessiné de la disposition."""

    clicked = pyqtSignal(str)

    def __init__(self, style: str):
        super().__init__()
        self.style, self.selected, self.position, self.arrange = style, False, "bottom", "spread"
        self.setFixedSize(212, 178)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(style_desc(style))
        self.setAccessibleName(style_title(style))

    def set_state(self, selected: bool, position: str, arrange: str) -> None:
        self.selected, self.position, self.arrange = selected, position, arrange
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.style)

    def draw_preview(self, p: QPainter, r: QRectF) -> None:
        clip = QPainterPath()
        clip.addRoundedRect(r, 10, 10)
        p.save()
        p.setClipPath(clip)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor("#6a1636"))
        g.setColorAt(1, QColor("#2a1042"))
        p.fillRect(r, g)
        bar, ink, h, gap = QColor(30, 10, 28, 235), QColor(255, 255, 255, 170), 14.0, 8.0
        y = r.bottom() - h - gap if self.position == "bottom" else r.top() + gap
        p.setPen(Qt.NoPen)

        def shape(x, w, rounded=True):
            p.setBrush(bar)
            p.drawRoundedRect(QRectF(x, y, w, h), h / 2 if rounded else 0, h / 2 if rounded else 0)
            n = max(1, int((w - 12) // 12))
            p.setBrush(ink)
            for i in range(min(n, 5)):
                p.drawEllipse(QRectF(x + 8 + i * 12, y + h / 2 - 2.5, 5, 5))

        L, R_ = r.left() + gap, r.right() - gap
        if self.style == "capsules":
            ws = [44, 58, 30, 36]
            if self.arrange == "center":
                total = sum(ws) + 3 * 5
                x = r.center().x() - total / 2
                for w in ws:
                    shape(x, w)
                    x += w + 5
            else:
                shape(L, ws[0])
                shape(r.center().x() - ws[1] / 2, ws[1])
                shape(R_ - ws[3] - ws[2] - 5, ws[2])
                shape(R_ - ws[3], ws[3])
        elif self.style == "single":
            shape(L + 6, r.width() - 2 * (gap + 6))
        else:
            yb = r.bottom() - h - 4 if self.position == "bottom" else r.top()
            p.setBrush(bar)
            p.drawRect(QRectF(r.left(), yb, r.width(), h + 4))
            p.setBrush(ink)
            for i in range(6):
                p.drawEllipse(QRectF(r.left() + 12 + i * 12, yb + (h + 4) / 2 - 2.5, 5, 5))
        p.restore()

    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        card = QRectF(1, 1, self.width() - 2, self.height() - 2)
        p.setBrush(QColor(255, 255, 255, 14 if not self.selected else 26))
        p.setPen(QPen(ACCENT if self.selected else QColor(255, 255, 255, 40), 2 if self.selected else 1))
        p.drawRoundedRect(card, 16, 16)
        self.draw_preview(p, QRectF(10, 10, self.width() - 20, 104))
        p.setPen(QColor("#f6e9f0"))
        f = p.font()
        f.setBold(True)
        p.setFont(f)
        p.drawText(QRectF(12, 120, self.width() - 40, 20), Qt.AlignLeft | Qt.AlignVCenter, style_title(self.style))
        f.setBold(False)
        f.setPointSizeF(max(7.5, f.pointSizeF() - 1.5))
        p.setFont(f)
        p.setPen(QColor(255, 255, 255, 150))
        p.drawText(QRectF(12, 141, self.width() - 24, 34), Qt.AlignLeft | Qt.TextWordWrap, style_desc(self.style))
        if self.selected:                                     # pastille de sélection (dessinée, sans emoji)
            c = QRectF(self.width() - 30, 118, 18, 18)
            p.setPen(Qt.NoPen)
            p.setBrush(ACCENT)
            p.drawEllipse(c)
            pen = QPen(QColor("white"), 2)
            pen.setCapStyle(Qt.RoundCap)
            pen.setJoinStyle(Qt.RoundJoin)
            p.setPen(pen)
            p.drawPolyline(*[QPointF(c.left() + a, c.top() + b) for a, b in ((4.5, 9.5), (8, 13), (13.5, 5.5))])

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
        row.addStretch(1)
        root.addLayout(row)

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
            c.set_state(s == self.style, pos, arr)
        self.stack.setCurrentIndex(STYLES.index(self.style))

    def select(self, style: str) -> None:
        if style in STYLES and style != self.style:
            self.style = style
            self.refresh_cards()
            self.schedule()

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
        else:
            self.status.setText(_("Taskbar updated."))
        self.applied.emit(res)
        if self._pending:
            self._pending = False
            self.apply_now()
