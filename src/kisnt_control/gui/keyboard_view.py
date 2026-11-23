"""Interactive drawing of the KN85."""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..keys import KN85_KEYS, Key
from . import theme

# Retro Beige colourway: orange accents, warm grey modifiers, cream alphas.
_ORANGE = {0x29, 0x28}                       # Esc, Enter
_GREY = {0x2B, 0x39, 0xE0, 0xE1, 0xE2, 0xE3, 0xE4, 0xE5, 0xE6, 0xAF, 0x2A, 0x31,
         0x46, 0x48, 0x49, 0x4A, 0x4B, 0x4C, 0x4D, 0x4E, 0x4F, 0x50, 0x51, 0x52}

SRC_X0, SRC_Y0, SRC_W, SRC_H = 36, 14, 728, 282   # bounding box of the layout


def cap_color(k: Key) -> QColor:
    if k.usage in _ORANGE:
        return QColor(theme.ACCENT)
    if k.usage in _GREY:
        return QColor(theme.GREY_CAP)
    return QColor(theme.CREAM)


class KeyboardView(QWidget):
    """Modes: 'select' (plain), 'colors' (per-key RGB), 'keymap' (badges)."""

    selectionChanged = Signal(list)        # list[int] of key indices
    keyClicked = Signal(int)

    def __init__(self, parent=None, mode: str = "select", multi: bool = True):
        super().__init__(parent)
        self.mode = mode
        self.multi = multi
        self.selected: set[int] = set()
        self.colors: dict[int, tuple[int, int, int]] = {}
        self.badges: dict[int, str] = {}
        self.disabled: set[int] = set()
        self._drag_add: bool | None = None
        self.setMouseTracking(True)
        self._hover: int | None = None
        self.setMinimumSize(560, 230)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)

    # -- public API ------------------------------------------------------
    def set_colors(self, colors: dict[int, tuple[int, int, int]]) -> None:
        self.colors = dict(colors)
        self.update()

    def set_badges(self, badges: dict[int, str]) -> None:
        self.badges = dict(badges)
        self.update()

    def set_selection(self, keys) -> None:
        self.selected = set(keys)
        self.update()
        self.selectionChanged.emit(sorted(self.selected))

    def select_all(self) -> None:
        self.set_selection(k.index for k in KN85_KEYS if k.index not in self.disabled)

    def clear_selection(self) -> None:
        self.set_selection([])

    def heightForWidth(self, w: int) -> int:  # noqa: N802 (Qt API)
        return int(w * SRC_H / SRC_W) + 30

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    # -- geometry ----------------------------------------------------------
    def _transform(self) -> tuple[float, float, float]:
        pad = 18
        avail_w, avail_h = self.width() - 2 * pad, self.height() - 2 * pad
        s = min(avail_w / SRC_W, avail_h / SRC_H)
        ox = (self.width() - SRC_W * s) / 2 - SRC_X0 * s
        oy = (self.height() - SRC_H * s) / 2 - SRC_Y0 * s
        return s, ox, oy

    def key_rect(self, k: Key) -> QRectF:
        s, ox, oy = self._transform()
        return QRectF(ox + k.x * s, oy + k.y * s, k.w * s, k.h * s)

    def key_at(self, pos: QPointF) -> Key | None:
        for k in KN85_KEYS:
            if self.key_rect(k).contains(pos):
                return k
        return None

    # -- painting ------------------------------------------------------------
    def paintEvent(self, _ev):  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        s, ox, oy = self._transform()

        # case
        case = QRectF(ox + (SRC_X0 - 4) * s, oy + (SRC_Y0 - 4) * s, (SRC_W + 8) * s, (SRC_H + 8) * s)
        grad = QLinearGradient(case.topLeft(), case.bottomLeft())
        grad.setColorAt(0, QColor("#2b2d31"))
        grad.setColorAt(1, QColor("#1d1f22"))
        p.setPen(QPen(QColor(theme.BORDER), 1))
        p.setBrush(grad)
        p.drawRoundedRect(case, 14 * s, 14 * s)

        font = QFont(self.font())
        for k in KN85_KEYS:
            r = self.key_rect(k).adjusted(1.5 * s, 1.5 * s, -1.5 * s, -1.5 * s)
            sel = k.index in self.selected
            dis = k.index in self.disabled
            led = self.colors.get(k.index) if self.mode == "colors" else None

            # LED glow under the cap
            if led is not None:
                glow = QColor(*led)
                if glow.value() > 8:
                    g = QColor(glow)
                    g.setAlpha(150)
                    p.setPen(Qt.NoPen)
                    p.setBrush(g)
                    p.drawRoundedRect(r.adjusted(-2 * s, -2 * s, 2 * s, 2 * s), 7 * s, 7 * s)

            base = cap_color(k)
            if led is not None:
                lc = QColor(*led)
                base = QColor(
                    int(base.red() * 0.35 + lc.red() * 0.65),
                    int(base.green() * 0.35 + lc.green() * 0.65),
                    int(base.blue() * 0.35 + lc.blue() * 0.65),
                ) if lc.value() > 8 else QColor("#3a3c40")
            if dis:
                base = base.darker(220)

            # key body + top surface for a sculpted look
            p.setPen(Qt.NoPen)
            p.setBrush(base.darker(135))
            p.drawRoundedRect(r, 6 * s, 6 * s)
            top = r.adjusted(3 * s, 2 * s, -3 * s, -5 * s)
            tg = QLinearGradient(top.topLeft(), top.bottomLeft())
            tg.setColorAt(0, base.lighter(108))
            tg.setColorAt(1, base)
            p.setBrush(tg)
            p.drawRoundedRect(top, 5 * s, 5 * s)

            if k.index == self._hover and not dis:
                p.setPen(QPen(QColor(255, 255, 255, 90), 1.5))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r, 6 * s, 6 * s)
            if sel:
                p.setPen(QPen(QColor(theme.ACCENT), 2.6))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(r.adjusted(-1, -1, 1, 1), 7 * s, 7 * s)

            # legend
            lum = 0.299 * base.red() + 0.587 * base.green() + 0.114 * base.blue()
            p.setPen(QColor("#2a2622") if lum > 140 else QColor("#f3eee6"))
            label_rect = top.adjusted(3 * s, 2 * s, -3 * s, -2 * s)
            px = max(7, int(10.5 * s if len(k.label) <= 2 else 8.5 * s))
            font.setBold(len(k.label) <= 2)
            font.setPixelSize(px)
            p.setFont(font)
            while px > 6 and p.fontMetrics().horizontalAdvance(k.label) > label_rect.width():
                px -= 1
                font.setPixelSize(px)
                p.setFont(font)
            badge = self.badges.get(k.index) if self.mode == "keymap" else None
            if badge:
                p.drawText(label_rect, Qt.AlignLeft | Qt.AlignTop, k.label)
                self._draw_badge(p, r, badge, s)
            else:
                p.drawText(label_rect, Qt.AlignCenter, k.label)
        p.end()

    def _draw_badge(self, p: QPainter, r: QRectF, text: str, s: float) -> None:
        f = QFont(self.font())
        f.setPixelSize(max(7, int(8 * s)))
        f.setBold(True)
        p.setFont(f)
        fm = p.fontMetrics()
        t = fm.elidedText(text, Qt.ElideRight, int(r.width() - 4 * s))
        tw = fm.horizontalAdvance(t) + 6 * s
        br = QRectF(r.center().x() - tw / 2, r.bottom() - 13 * s, tw, 11 * s)
        path = QPainterPath()
        path.addRoundedRect(br, 3 * s, 3 * s)
        p.fillPath(path, QColor(theme.ACCENT))
        p.setPen(QColor("#1b1410"))
        p.drawText(br, Qt.AlignCenter, t)

    # -- interaction -------------------------------------------------------
    def mousePressEvent(self, ev):  # noqa: N802
        k = self.key_at(ev.position())
        if not k or k.index in self.disabled:
            if not (ev.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier)) and self.multi:
                self.clear_selection()
            return
        self.keyClicked.emit(k.index)
        additive = self.multi and bool(ev.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier | Qt.MetaModifier))
        if not self.multi:
            self.set_selection([k.index])
            return
        if additive:
            self._drag_add = k.index not in self.selected
            sel = set(self.selected)
            (sel.add if self._drag_add else sel.discard)(k.index)
            self.set_selection(sel)
        else:
            self._drag_add = True
            self.set_selection([k.index])

    def mouseMoveEvent(self, ev):  # noqa: N802
        k = self.key_at(ev.position())
        hover = k.index if k else None
        if hover != self._hover:
            self._hover = hover
            self.update()
        if self.multi and self._drag_add is not None and ev.buttons() & Qt.LeftButton and k \
                and k.index not in self.disabled:
            sel = set(self.selected)
            if self._drag_add and k.index not in sel:
                sel.add(k.index)
                self.set_selection(sel)
            elif not self._drag_add and k.index in sel:
                sel.discard(k.index)
                self.set_selection(sel)
        self.setToolTip(k.label if k else "")

    def mouseReleaseEvent(self, _ev):  # noqa: N802
        self._drag_add = None

    def leaveEvent(self, _ev):  # noqa: N802
        self._hover = None
        self.update()
