"""Built-in firmware lighting effects."""

from __future__ import annotations

import colorsys
import math
import time

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QGridLayout, QHBoxLayout, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from ... import protocol as P
from ...keys import KN85_KEYS
from ..keyboard_view import KeyboardView
from ..widgets import Card, ColorPicker, LabeledSlider, Toggle, hint, page_header

DIRECTIONS = {0: "→  Left to right", 1: "←  Right to left", 2: "↓  Top to bottom", 3: "↑  Bottom to top"}


class LightingPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        e = ctx.profile.effect

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        outer.addWidget(scroll)
        body = QWidget()
        scroll.setWidget(body)
        root = QVBoxLayout(body)
        root.setContentsMargins(28, 24, 28, 28)
        root.setSpacing(16)
        root.addWidget(page_header("Lighting effects",
                                   "The 19 animations built into the KN85 firmware. Changes apply instantly."))

        self.preview = KeyboardView(mode="colors")
        self.preview.setEnabled(False)
        prev_card = Card("Preview")
        prev_card.add(self.preview)
        root.addWidget(prev_card)

        # effect grid
        grid_card = Card("Effect")
        grid = QGridLayout()
        grid.setSpacing(8)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        for i, info in enumerate(P.EFFECTS):
            b = QPushButton(info.name)
            b.setObjectName("EffectTile")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setMinimumHeight(44)
            self.group.addButton(b, info.mode)
            grid.addWidget(b, i // 5, i % 5)
            if info.mode == e.mode:
                b.setChecked(True)
        self.group.idClicked.connect(self._mode_changed)
        grid_card.add(grid)
        root.addWidget(grid_card)

        row = QHBoxLayout()
        row.setSpacing(16)

        self.color_card = Card("Colour")
        self.colorful = Toggle("Rainbow (colourful)")
        self.colorful.setChecked(e.colorful)
        self.colorful.toggled.connect(self._changed)
        self.picker = ColorPicker(color=e.color)
        self.picker.colorChanged.connect(self._color_picked)
        self.color_card.add(self.colorful)
        self.color_card.add(self.picker)
        row.addWidget(self.color_card, 3)

        self.param_card = Card("Parameters")
        self.bright = LabeledSlider("Brightness", 0, P.BRIGHTNESS_MAX, e.brightness,
                                    lambda v: "Off" if v == 0 else f"{v} / {P.BRIGHTNESS_MAX}")
        self.speed = LabeledSlider("Speed", 0, P.SPEED_MAX, e.speed, lambda v: f"{v} / {P.SPEED_MAX}")
        self.bright.valueChanged.connect(self._changed)
        self.speed.valueChanged.connect(self._changed)
        self.param_card.add(self.bright)
        self.param_card.add(self.speed)
        self.dir_row = QHBoxLayout()
        self.dir_group = QButtonGroup(self)
        self.dir_buttons: dict[int, QPushButton] = {}
        for d, label in DIRECTIONS.items():
            b = QPushButton(label)
            b.setObjectName("Chip")
            b.setCheckable(True)
            self.dir_group.addButton(b, d)
            self.dir_buttons[d] = b
            self.dir_row.addWidget(b)
        self.dir_group.idClicked.connect(lambda _d: self._changed())
        self.dir_label = hint("Direction")
        self.param_card.add(self.dir_label)
        self.param_card.add(self.dir_row)
        self.param_card.lay.addStretch(1)
        row.addWidget(self.param_card, 2)
        root.addLayout(row)
        root.addStretch(1)

        self._debounce = QTimer(self, singleShot=True, interval=180)
        self._debounce.timeout.connect(self._apply)
        self._anim = QTimer(self, interval=60)
        self._anim.timeout.connect(self._tick_preview)
        self._anim.start()
        self._sync_controls()
        if e.direction in self.dir_buttons:
            self.dir_buttons[e.direction].setChecked(True)

    # -- state --------------------------------------------------------------
    def effect(self) -> P.Effect:
        return P.Effect(
            mode=self.group.checkedId() if self.group.checkedId() >= 0 else 1,
            color=self.picker.color(),
            colorful=self.colorful.isChecked(),
            brightness=self.bright.value(),
            speed=self.speed.value(),
            direction=max(0, self.dir_group.checkedId()),
        )

    def _sync_controls(self):
        info = P.EFFECT_BY_MODE.get(self.group.checkedId(), P.EFFECTS[0])
        self.colorful.setVisible(info.has(P.CAP_COLORFUL))
        has_color = info.has(P.CAP_COLOR)
        self.picker.setEnabled(has_color and not (info.has(P.CAP_COLORFUL) and self.colorful.isChecked()))
        self.color_card.setVisible(has_color or info.has(P.CAP_COLORFUL))
        self.bright.setVisible(info.has(P.CAP_BRIGHTNESS))
        self.speed.setVisible(info.has(P.CAP_SPEED))
        dirs = ([0, 1] if info.has(P.CAP_DIR_LR) else []) + ([2, 3] if info.has(P.CAP_DIR_UD) else [])
        for d, b in self.dir_buttons.items():
            b.setVisible(d in dirs)
        self.dir_label.setVisible(bool(dirs))
        if dirs and self.dir_group.checkedId() not in dirs:
            self.dir_buttons[dirs[0]].setChecked(True)
        self.param_card.setVisible(info.mode != 0)

    def _mode_changed(self, _mode):
        self._sync_controls()
        self._changed()

    def _color_picked(self, _c):
        if self.colorful.isVisible() and self.colorful.isChecked():
            self.colorful.blockSignals(True)
            self.colorful.setChecked(False)
            self.colorful.blockSignals(False)
            self._sync_controls()
        self._changed()

    def _changed(self, *_):
        self._sync_controls()
        self._debounce.start()

    def _apply(self):
        e = self.effect()
        self.ctx.profile.effect = e
        self.ctx.profile.lighting_mode = "effect"
        self.ctx.save()
        self.ctx.run("Lighting effect", lambda kb: kb.set_effect(e), quiet=True)

    # -- animated preview -------------------------------------------------------
    def _tick_preview(self):
        if not self.isVisible():
            return
        e = self.effect()
        t = time.monotonic() * (0.3 + e.speed * 0.25)
        scale = (e.brightness / P.BRIGHTNESS_MAX) if e.mode else 0
        cols = {}
        for k in KN85_KEYS:
            if e.mode == 0 or scale == 0:
                cols[k.index] = (0, 0, 0)
                continue
            if e.colorful or not P.EFFECT_BY_MODE[e.mode].has(P.CAP_COLOR):
                axis = k.y / 300 if e.direction in (2, 3) else k.x / 800
                if e.direction in (1, 3):
                    axis = 1 - axis
                h = (axis - (0 if e.mode == 1 else t * 0.25)) % 1.0
                r, g, b = colorsys.hsv_to_rgb(h, 1, 1)
                rgb = (r * 255, g * 255, b * 255)
            else:
                rgb = e.color
            if e.mode == 7:   # breath
                f = 0.5 + 0.5 * math.sin(t * 2)
            elif e.mode in (4, 5, 2, 3, 13, 15):  # sparkly / reactive
                f = 0.35 + 0.65 * (0.5 + 0.5 * math.sin(t * 3 + k.index * 1.7))
            else:
                f = 1.0
            cols[k.index] = tuple(int(c * scale * f) for c in rgb)
        self.preview.set_colors(cols)

    def refresh(self):
        pass
