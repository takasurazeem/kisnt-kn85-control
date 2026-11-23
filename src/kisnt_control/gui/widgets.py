"""Small reusable widgets."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QColor, QConicalGradient, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QPushButton, QSlider, QVBoxLayout, QWidget)

from . import theme

SWATCHES = [
    (255, 255, 255), (237, 227, 209), (232, 119, 46), (255, 40, 30), (255, 0, 120),
    (180, 0, 255), (60, 60, 255), (0, 170, 255), (0, 255, 200), (40, 255, 60),
    (200, 255, 0), (255, 200, 0),
]


class Card(QFrame):
    def __init__(self, title: str | None = None, parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(16, 14, 16, 16)
        self.lay.setSpacing(10)
        if title:
            t = QLabel(title.upper())
            t.setObjectName("SectionLabel")
            self.lay.addWidget(t)

    def add(self, w):
        if isinstance(w, QWidget):
            self.lay.addWidget(w)
        else:
            self.lay.addLayout(w)
        return w


def page_header(title: str, subtitle: str) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 6)
    lay.setSpacing(2)
    t = QLabel(title)
    t.setObjectName("PageTitle")
    s = QLabel(subtitle)
    s.setObjectName("PageSub")
    s.setWordWrap(True)
    lay.addWidget(t)
    lay.addWidget(s)
    return w


def hint(text: str) -> QLabel:
    l = QLabel(text)
    l.setObjectName("Hint")
    l.setWordWrap(True)
    return l


class HueWheel(QWidget):
    """Hue/saturation wheel (value is fixed at 100%)."""

    changed = Signal(QColor)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(150, 150)
        self._color = QColor(255, 0, 0)

    def set_color(self, c: QColor) -> None:
        self._color = QColor(c)
        self.update()

    def paintEvent(self, _ev):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(4, 4, self.width() - 8, self.height() - 8)
        cg = QConicalGradient(r.center(), 0)
        for i in range(7):
            cg.setColorAt(i / 6, QColor.fromHsvF((i / 6) % 1.0, 1, 1))
        p.setPen(Qt.NoPen)
        p.setBrush(cg)
        p.drawEllipse(r)
        rg = QRadialGradient(r.center(), r.width() / 2)
        rg.setColorAt(0, QColor(255, 255, 255, 255))
        rg.setColorAt(1, QColor(255, 255, 255, 0))
        p.setBrush(rg)
        p.drawEllipse(r)
        # marker
        h, s, _v, _ = self._color.getHsvF()
        import math
        ang = (h if h >= 0 else 0) * 2 * math.pi
        rad = s * r.width() / 2
        cx = r.center().x() + math.cos(ang) * rad
        cy = r.center().y() - math.sin(ang) * rad
        p.setPen(QPen(QColor("#111"), 2))
        p.setBrush(self._color)
        p.drawEllipse(QRectF(cx - 7, cy - 7, 14, 14))
        p.end()

    def _pick(self, pos):
        import math
        r = QRectF(4, 4, self.width() - 8, self.height() - 8)
        dx, dy = pos.x() - r.center().x(), r.center().y() - pos.y()
        s = min(1.0, math.hypot(dx, dy) / (r.width() / 2))
        h = (math.atan2(dy, dx) / (2 * math.pi)) % 1.0
        self._color = QColor.fromHsvF(h, s, 1.0)
        self.update()
        self.changed.emit(self._color)

    def mousePressEvent(self, ev):  # noqa: N802
        self._pick(ev.position())

    def mouseMoveEvent(self, ev):  # noqa: N802
        if ev.buttons() & Qt.LeftButton:
            self._pick(ev.position())


class ColorPicker(QWidget):
    colorChanged = Signal(tuple)

    def __init__(self, parent=None, color=(255, 0, 0)):
        super().__init__(parent)
        self._color = QColor(*color)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(16)
        self.wheel = HueWheel()
        self.wheel.set_color(self._color)
        self.wheel.changed.connect(self._from_wheel)
        lay.addWidget(self.wheel)

        right = QVBoxLayout()
        right.setSpacing(8)
        grid = QGridLayout()
        grid.setSpacing(6)
        for i, rgb in enumerate(SWATCHES):
            b = QPushButton()
            b.setFixedSize(26, 26)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(f"background: rgb{rgb}; border-radius: 13px; border: 2px solid {theme.BORDER};")
            b.clicked.connect(lambda _=False, c=rgb: self.set_color(c, emit=True))
            grid.addWidget(b, i // 6, i % 6)
        right.addLayout(grid)
        row = QHBoxLayout()
        self.preview = QLabel()
        self.preview.setFixedSize(34, 34)
        self.hex = QLineEdit()
        self.hex.setMaxLength(7)
        self.hex.setFixedWidth(90)
        self.hex.editingFinished.connect(self._from_hex)
        more = QPushButton("More…")
        more.clicked.connect(self._dialog)
        row.addWidget(self.preview)
        row.addWidget(self.hex)
        row.addWidget(more)
        row.addStretch(1)
        right.addLayout(row)
        right.addStretch(1)
        lay.addLayout(right, 1)
        self._sync()

    def color(self) -> tuple[int, int, int]:
        return (self._color.red(), self._color.green(), self._color.blue())

    def set_color(self, rgb, emit: bool = False) -> None:
        self._color = QColor(*rgb)
        self.wheel.set_color(self._color)
        self._sync()
        if emit:
            self.colorChanged.emit(self.color())

    def _sync(self):
        self.preview.setStyleSheet(
            f"background: {self._color.name()}; border-radius: 8px; border: 1px solid {theme.BORDER};")
        self.hex.setText(self._color.name().upper())

    def _from_wheel(self, c: QColor):
        self._color = c
        self._sync()
        self.colorChanged.emit(self.color())

    def _from_hex(self):
        c = QColor(self.hex.text().strip())
        if c.isValid():
            self.set_color((c.red(), c.green(), c.blue()), emit=True)
        else:
            self._sync()

    def _dialog(self):
        c = QColorDialog.getColor(self._color, self, "Pick a colour")
        if c.isValid():
            self.set_color((c.red(), c.green(), c.blue()), emit=True)


class Toggle(QCheckBox):
    """iOS-style switch drawn by hand so it looks the same on every OS."""

    def __init__(self, text: str = "", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(26)

    def sizeHint(self):  # noqa: N802
        sh = super().sizeHint()
        sh.setWidth(sh.width() + 28)
        sh.setHeight(max(26, sh.height()))
        return sh

    def hitButton(self, pos):  # noqa: N802
        return self.rect().contains(pos)

    def paintEvent(self, _ev):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = 20
        y = (self.height() - h) / 2
        track = QRectF(0, y, 38, h)
        on = self.isChecked()
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(theme.ACCENT if on else theme.BORDER))
        if not self.isEnabled():
            p.setOpacity(0.4)
        p.drawRoundedRect(track, h / 2, h / 2)
        knob = QRectF(track.right() - h + 2 if on else track.left() + 2, y + 2, h - 4, h - 4)
        p.setBrush(QColor(theme.CREAM))
        p.drawEllipse(knob)
        p.setPen(QColor(theme.TEXT))
        p.drawText(QRectF(48, 0, self.width() - 48, self.height()), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        p.end()


class LabeledSlider(QWidget):
    valueChanged = Signal(int)

    def __init__(self, label: str, lo: int, hi: int, value: int, fmt=str, parent=None):
        super().__init__(parent)
        self.fmt = fmt
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        top = QHBoxLayout()
        self.title = QLabel(label)
        self.val = QLabel()
        self.val.setObjectName("Hint")
        top.addWidget(self.title)
        top.addStretch(1)
        top.addWidget(self.val)
        lay.addLayout(top)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(lo, hi)
        self.slider.setValue(value)
        self.slider.setPageStep(1)
        self.slider.valueChanged.connect(self._changed)
        lay.addWidget(self.slider)
        self._changed(value, emit=False)

    def value(self) -> int:
        return self.slider.value()

    def setValue(self, v: int) -> None:  # noqa: N802
        self.slider.blockSignals(True)
        self.slider.setValue(v)
        self.slider.blockSignals(False)
        self._changed(v, emit=False)

    def _changed(self, v, emit=True):
        self.val.setText(self.fmt(v))
        if emit:
            self.valueChanged.emit(v)


def gradient_bar(colors: list[str]) -> QLinearGradient:
    g = QLinearGradient(0, 0, 1, 0)
    g.setCoordinateMode(QLinearGradient.ObjectBoundingMode)
    for i, c in enumerate(colors):
        g.setColorAt(i / max(1, len(colors) - 1), QColor(c))
    return g
