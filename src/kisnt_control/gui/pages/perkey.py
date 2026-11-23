"""Per-key RGB ("user lighting")."""

from __future__ import annotations

import colorsys

from PySide6.QtWidgets import QHBoxLayout, QPushButton, QScrollArea, QVBoxLayout, QWidget

from ... import protocol as P
from ...keys import KN85_KEYS
from ..keyboard_view import KeyboardView
from ..widgets import Card, ColorPicker, LabeledSlider, hint, page_header

WASD = {39, 56, 57, 58}
ARROWS = {101, 99, 100, 102}
_READBACK_GAIN = 255 / 190      # the firmware reports colours ~25% dimmer


def _rainbow(axis: str):
    out = {}
    for k in KN85_KEYS:
        v = (k.x / 800) if axis == "x" else (k.y / 300)
        r, g, b = colorsys.hsv_to_rgb(v * 0.85, 1, 1)
        out[k.index] = (int(r * 255), int(g * 255), int(b * 255))
    return out


PRESETS = {
    "Rainbow": lambda: _rainbow("x"),
    "Vertical rainbow": lambda: _rainbow("y"),
    "Retro Beige": lambda: {k.index: ((232, 119, 46) if k.usage in (0x29, 0x28, 0x2C)
                                      else (255, 214, 160)) for k in KN85_KEYS},
    "Gaming (WASD)": lambda: {k.index: ((255, 30, 20) if k.index in WASD | ARROWS
                                        else (20, 20, 60)) for k in KN85_KEYS},
    "Ice": lambda: {k.index: (int(60 + k.x / 800 * 120), int(160 + k.x / 800 * 90), 255) for k in KN85_KEYS},
}


class PerKeyPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.colors: dict[int, tuple[int, int, int]] = dict(ctx.profile.perkey) or PRESETS["Retro Beige"]()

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
        root.addWidget(page_header(
            "Per-key RGB",
            "Click or drag across keys to select them (Ctrl/Shift adds), pick a colour and paint. "
            "The layout is stored on the keyboard."))

        kb_card = Card()
        self.view = KeyboardView(mode="colors")
        self.view.set_colors(self.colors)
        kb_card.add(self.view)
        sel_row = QHBoxLayout()
        for text, fn in [("Select all", self.view.select_all), ("Clear selection", self.view.clear_selection),
                         ("Select WASD", lambda: self.view.set_selection(WASD)),
                         ("Select arrows", lambda: self.view.set_selection(ARROWS))]:
            b = QPushButton(text)
            b.clicked.connect(fn)
            sel_row.addWidget(b)
        sel_row.addStretch(1)
        self.sel_info = hint("Nothing selected")
        sel_row.addWidget(self.sel_info)
        kb_card.add(sel_row)
        root.addWidget(kb_card)
        self.view.selectionChanged.connect(self._sel_changed)

        row = QHBoxLayout()
        row.setSpacing(16)
        color_card = Card("Paint")
        self.picker = ColorPicker(color=(232, 119, 46))
        color_card.add(self.picker)
        btns = QHBoxLayout()
        paint = QPushButton("Paint selected")
        paint.setObjectName("Primary")
        paint.clicked.connect(self._paint)
        off = QPushButton("Turn selected off")
        off.clicked.connect(lambda: self._paint((0, 0, 0)))
        fill = QPushButton("Fill every key")
        fill.clicked.connect(self._fill)
        btns.addWidget(paint)
        btns.addWidget(off)
        btns.addWidget(fill)
        btns.addStretch(1)
        color_card.add(btns)
        self.picker.colorChanged.connect(lambda _c: self.view.selected and self._paint())
        row.addWidget(color_card, 3)

        side = Card("Presets & keyboard")
        for name in PRESETS:
            b = QPushButton(name)
            b.clicked.connect(lambda _=False, n=name: self._preset(n))
            side.add(b)
        self.bright = LabeledSlider("Brightness", 0, P.BRIGHTNESS_MAX, ctx.profile.perkey_brightness,
                                    lambda v: f"{v} / {P.BRIGHTNESS_MAX}")
        side.add(self.bright)
        self.read_btn = QPushButton("Import from keyboard")
        self.read_btn.setToolTip("Read the colours currently stored on the keyboard (USB only)")
        self.read_btn.clicked.connect(self._read)
        side.add(self.read_btn)
        apply = QPushButton("Apply to keyboard")
        apply.setObjectName("Primary")
        apply.clicked.connect(self.apply)
        side.add(apply)
        side.lay.addStretch(1)
        row.addWidget(side, 1)
        root.addLayout(row)
        root.addStretch(1)

    def _sel_changed(self, keys):
        self.sel_info.setText(f"{len(keys)} key{'s' if len(keys) != 1 else ''} selected" if keys
                              else "Nothing selected")

    def _paint(self, rgb=None):
        rgb = rgb or self.picker.color()
        if not self.view.selected:
            self.ctx.toast("Select some keys first")
            return
        for i in self.view.selected:
            self.colors[i] = rgb
        self.view.set_colors(self.colors)

    def _fill(self):
        rgb = self.picker.color()
        self.colors = {k.index: rgb for k in KN85_KEYS}
        self.view.set_colors(self.colors)

    def _preset(self, name):
        self.colors = PRESETS[name]()
        self.view.set_colors(self.colors)

    def _read(self):
        def job(kb):
            data = kb.read_custom_colors()
            return data

        def done(result):
            if result is None:
                return
            self.colors = {k.index: tuple(min(255, round(c * _READBACK_GAIN)) for c in result.get(k.index, (0, 0, 0)))
                           for k in KN85_KEYS}
            self.view.set_colors(self.colors)
        self.ctx.run("Import colours", job, on_result=done)

    def apply(self):
        colors = dict(self.colors)
        b = self.bright.value()
        self.ctx.profile.perkey = colors
        self.ctx.profile.perkey_brightness = b
        self.ctx.profile.lighting_mode = "perkey"
        self.ctx.save()
        self.ctx.run("Per-key lighting", lambda kb: kb.set_custom_colors(colors, b))

    def refresh(self):
        self.read_btn.setEnabled(self.ctx.worker.wired)
