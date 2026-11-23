"""Key remapping for the base and Fn layers."""

from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QLabel, QLineEdit, QPushButton, QScrollArea, QSpinBox,
                               QStackedWidget, QVBoxLayout, QWidget)

from ... import protocol as P
from ...keys import (CONSUMER_NAMES, CONSUMER_USAGES, KEY_BY_INDEX, KN85_KEYS, MODIFIER_NAMES,
                     USAGE_NAMES, modifier_text)
from ...profile import HostAction
from .. import qtkeys
from ..keyboard_view import KeyboardView
from ..widgets import Card, hint, page_header

KINDS = [
    ("default", "Default (factory function)"),
    ("key", "Key or shortcut"),
    ("consumer", "Media & app key"),
    ("mouse", "Mouse button"),
    ("wheel", "Scroll wheel"),
    ("macro", "Run macro"),
    ("host", "Open website / program"),
    ("disabled", "Disable key"),
]
MOUSE = [(P.MouseButton.LEFT, "Left click"), (P.MouseButton.RIGHT, "Right click"),
         (P.MouseButton.MIDDLE, "Middle click"), (P.MouseButton.DOUBLE_CLICK, "Double click"),
         (P.MouseButton.BACK, "Back (button 4)"), (P.MouseButton.FORWARD, "Forward (button 5)")]
MACRO_MODES = [(P.MacroMode.ONCE, "Play once"), (P.MacroMode.REPEAT, "Play N times"),
               (P.MacroMode.TOGGLE, "Loop until pressed again"), (P.MacroMode.HOLD, "Loop while held"),
               (P.MacroMode.CLICK, "Click to play")]


def describe(a: P.KeyAction, ctx=None) -> str:
    if a.kind == "key":
        name = USAGE_NAMES.get(a.a, f"0x{a.a:02X}")
        mods = modifier_text(a.b)
        return f"{mods}+{name}" if mods else name
    if a.kind == "consumer":
        return CONSUMER_NAMES.get(a.a, f"Media 0x{a.a:03X}")
    if a.kind == "mouse":
        return dict(MOUSE).get(a.a, "Mouse")
    if a.kind == "wheel":
        return "Wheel up" if a.a else "Wheel down"
    if a.kind == "macro":
        if ctx and a.a < len(ctx.profile.macros):
            return "▶ " + ctx.profile.macros[a.a].name
        return f"Macro {a.a + 1}"
    if a.kind == "host":
        return "Open " + (a.text.split(":", 1)[1][:24] if ":" in a.text else "…")
    if a.kind == "disabled":
        return "Disabled"
    return ""


class KeyCapture(QPushButton):
    """Click, then press a key combination."""
    captured = Signal(int, int)      # usage, modifier mask

    def __init__(self):
        super().__init__("Click, then press a key…")
        self.setCheckable(True)
        self.setMinimumHeight(40)
        self.toggled.connect(lambda on: self.setText("Press a key combination now…" if on
                                                     else "Click, then press a key…"))

    def keyPressEvent(self, ev):  # noqa: N802
        if not self.isChecked():
            return super().keyPressEvent(ev)
        usage = qtkeys.usage_for_event(ev)
        if usage is None:
            return
        mods = qtkeys.modifier_mask(ev)
        if usage >= 0xE0:          # a lone modifier: wait for the release to decide
            self._pending_mod = usage
            return
        self.setChecked(False)
        self.captured.emit(usage, mods)

    def keyReleaseEvent(self, ev):  # noqa: N802
        usage = qtkeys.usage_for_event(ev)
        if self.isChecked() and usage is not None and usage >= 0xE0 and getattr(self, "_pending_mod", None) == usage:
            self.setChecked(False)
            self.captured.emit(usage, 0)
        self._pending_mod = None


class ActionEditor(QWidget):
    changed = Signal()

    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self._host_id = 0
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        self.kind = QComboBox()
        for k, label in KINDS:
            self.kind.addItem(label, k)
        lay.addWidget(self.kind)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack)

        # default / disabled
        self.stack.addWidget(hint("This key keeps its normal function."))
        # key
        kw = QWidget()
        kl = QVBoxLayout(kw)
        kl.setContentsMargins(0, 6, 0, 0)
        self.capture = KeyCapture()
        self.capture.captured.connect(self._captured)
        kl.addWidget(self.capture)
        self.usage = QComboBox()
        for u, name in sorted(USAGE_NAMES.items()):
            self.usage.addItem(f"{name}", u)
        self.usage.currentIndexChanged.connect(lambda _i: self.changed.emit())
        form = QFormLayout()
        form.addRow("Key", self.usage)
        kl.addLayout(form)
        mods = QHBoxLayout()
        self.mod_boxes: dict[int, QCheckBox] = {}
        for bit, name in MODIFIER_NAMES:
            cb = QCheckBox(name)
            cb.toggled.connect(lambda _v: self.changed.emit())
            self.mod_boxes[bit] = cb
            mods.addWidget(cb)
        kl.addLayout(mods)
        self.stack.addWidget(kw)
        # consumer
        self.consumer = QComboBox()
        for u, name in CONSUMER_USAGES:
            self.consumer.addItem(name, u)
        self.consumer.currentIndexChanged.connect(lambda _i: self.changed.emit())
        self.stack.addWidget(self._wrap(self.consumer))
        # mouse
        self.mouse = QComboBox()
        for v, name in MOUSE:
            self.mouse.addItem(name, int(v))
        self.mouse.currentIndexChanged.connect(lambda _i: self.changed.emit())
        self.stack.addWidget(self._wrap(self.mouse))
        # wheel
        self.wheel = QComboBox()
        self.wheel.addItem("Scroll up", 1)
        self.wheel.addItem("Scroll down", 0)
        self.wheel.currentIndexChanged.connect(lambda _i: self.changed.emit())
        self.stack.addWidget(self._wrap(self.wheel))
        # macro
        mw = QWidget()
        mf = QFormLayout(mw)
        self.macro = QComboBox()
        self.macro_mode = QComboBox()
        for v, name in MACRO_MODES:
            self.macro_mode.addItem(name, int(v))
        self.macro_count = QSpinBox()
        self.macro_count.setRange(1, 255)
        self.macro_count.setValue(1)
        for w in (self.macro, self.macro_mode):
            w.currentIndexChanged.connect(lambda _i: self.changed.emit())
        self.macro_count.valueChanged.connect(lambda _v: self.changed.emit())
        mf.addRow("Macro", self.macro)
        mf.addRow("Playback", self.macro_mode)
        mf.addRow("Repeat count", self.macro_count)
        mf.addRow(hint("Create macros on the Macros page. They are stored on the keyboard."))
        self.stack.addWidget(mw)
        # host
        hw = QWidget()
        hf = QFormLayout(hw)
        self.host_kind = QComboBox()
        self.host_kind.addItem("Website", "url")
        self.host_kind.addItem("Program / file", "program")
        self.host_target = QLineEdit()
        self.host_target.setPlaceholderText("https://example.com  or  /path/to/app")
        browse = QPushButton("Browse…")
        browse.clicked.connect(self._browse)
        trow = QHBoxLayout()
        trow.addWidget(self.host_target, 1)
        trow.addWidget(browse)
        hf.addRow("Open", self.host_kind)
        hf.addRow("Target", trow)
        hf.addRow(hint("Handled by this app while it is running (like the official driver). "
                       "The keyboard sends a notification and the app opens the target."))
        self.host_kind.currentIndexChanged.connect(lambda _i: self.changed.emit())
        self.host_target.editingFinished.connect(self.changed.emit)
        self.stack.addWidget(hw)
        # disabled
        self.stack.addWidget(hint("This key will do nothing."))

        self.kind.currentIndexChanged.connect(self._kind_changed)

    def _wrap(self, w):
        box = QWidget()
        l = QVBoxLayout(box)
        l.setContentsMargins(0, 6, 0, 0)
        l.addWidget(w)
        l.addStretch(1)
        return box

    def _browse(self):
        path, _ = QFileDialog.getOpenFileName(self, "Choose a program or file")
        if path:
            self.host_kind.setCurrentIndex(1)
            self.host_target.setText(path)
            self.changed.emit()

    def _kind_changed(self, i):
        self.stack.setCurrentIndex(i)
        self.changed.emit()

    def _captured(self, usage, mods):
        idx = self.usage.findData(usage)
        if idx >= 0:
            self.usage.blockSignals(True)
            self.usage.setCurrentIndex(idx)
            self.usage.blockSignals(False)
        for bit, cb in self.mod_boxes.items():
            cb.blockSignals(True)
            cb.setChecked(bool(mods & bit))
            cb.blockSignals(False)
        self.changed.emit()

    def refresh_macros(self):
        cur = self.macro.currentIndex()
        self.macro.blockSignals(True)
        self.macro.clear()
        for i, m in enumerate(self.ctx.profile.macros):
            self.macro.addItem(f"{i + 1}. {m.name}", i)
        self.macro.setCurrentIndex(max(0, min(cur, self.macro.count() - 1)))
        self.macro.blockSignals(False)

    def load(self, a: P.KeyAction):
        widgets = [self.kind, self.usage, self.consumer, self.mouse, self.wheel, self.macro,
                   self.macro_mode, self.macro_count, self.host_kind, *self.mod_boxes.values()]
        for w in widgets:
            w.blockSignals(True)
        self.refresh_macros()
        self.kind.setCurrentIndex([k for k, _ in KINDS].index(a.kind))
        self.stack.setCurrentIndex(self.kind.currentIndex())
        if a.kind == "key":
            self.usage.setCurrentIndex(max(0, self.usage.findData(a.a)))
            for bit, cb in self.mod_boxes.items():
                cb.setChecked(bool(a.b & bit))
        elif a.kind == "consumer":
            self.consumer.setCurrentIndex(max(0, self.consumer.findData(a.a)))
        elif a.kind == "mouse":
            self.mouse.setCurrentIndex(max(0, self.mouse.findData(a.a)))
        elif a.kind == "wheel":
            self.wheel.setCurrentIndex(0 if a.a else 1)
        elif a.kind == "macro":
            self.macro.setCurrentIndex(max(0, self.macro.findData(a.a)))
            self.macro_mode.setCurrentIndex(max(0, self.macro_mode.findData(a.b)))
            self.macro_count.setValue(max(1, a.c))
        elif a.kind == "host":
            kind, _, target = a.text.partition(":")
            self._host_id = a.a
            self.host_kind.setCurrentIndex(max(0, self.host_kind.findData(kind)))
            self.host_target.setText(target)
        for w in widgets:
            w.blockSignals(False)

    def action(self) -> P.KeyAction:
        k = self.kind.currentData()
        if k == "key":
            mods = sum(bit for bit, cb in self.mod_boxes.items() if cb.isChecked())
            return P.KeyAction.key(self.usage.currentData(), mods)
        if k == "consumer":
            return P.KeyAction.consumer(self.consumer.currentData())
        if k == "mouse":
            return P.KeyAction.mouse(self.mouse.currentData())
        if k == "wheel":
            return P.KeyAction.wheel(bool(self.wheel.currentData()))
        if k == "macro":
            if self.macro.count() == 0:
                return P.KeyAction.default()
            return P.KeyAction.macro(self.macro.currentData(), self.macro_mode.currentData(),
                                     self.macro_count.value())
        if k == "host":
            return P.KeyAction.host(self._host_id or self.ctx.next_host_id(),
                                    self.host_kind.currentData(), self.host_target.text().strip())
        if k == "disabled":
            return P.KeyAction.disabled()
        return P.KeyAction.default()


class KeymapPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.layer = "base"
        self.current: int | None = None
        self.dirty = {"base": False, "fn": False}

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
            "Key mapping",
            "Remap any key on the base layer or the Fn layer. Remapped keys show an orange badge."))

        top = QHBoxLayout()
        self.layer_group = QButtonGroup(self)
        for i, (lid, text) in enumerate([("base", "Base layer"), ("fn", "Fn layer")]):
            b = QPushButton(text)
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.setChecked(i == 0)
            self.layer_group.addButton(b, i)
            top.addWidget(b)
        self.layer_group.idClicked.connect(self._layer_changed)
        top.addStretch(1)
        reset = QPushButton("Reset this layer")
        reset.clicked.connect(self._reset_layer)
        top.addWidget(reset)
        self.apply_btn = QPushButton("Apply to keyboard")
        self.apply_btn.setObjectName("Primary")
        self.apply_btn.clicked.connect(self.apply)
        top.addWidget(self.apply_btn)
        root.addLayout(top)

        kb_card = Card()
        self.view = KeyboardView(mode="keymap", multi=False)
        self.view.disabled = {k.index for k in KN85_KEYS if k.is_fn}
        self.view.keyClicked.connect(self._key_clicked)
        kb_card.add(self.view)
        root.addWidget(kb_card)

        ed_card = Card("Selected key")
        self.key_title = QLabel("Click a key to remap it")
        self.key_title.setStyleSheet("font-size: 16px; font-weight: 700;")
        ed_card.add(self.key_title)
        self.editor = ActionEditor(ctx)
        self.editor.setEnabled(False)
        self.editor.changed.connect(self._edited)
        ed_card.add(self.editor)
        root.addWidget(ed_card)
        root.addStretch(1)
        self._refresh_badges()

    def _layer_map(self) -> dict[int, P.KeyAction]:
        return self.ctx.profile.keymap_base if self.layer == "base" else self.ctx.profile.keymap_fn

    def _layer_changed(self, i):
        self.layer = "base" if i == 0 else "fn"
        self._refresh_badges()
        if self.current is not None:
            self._key_clicked(self.current)

    def _key_clicked(self, idx):
        k = KEY_BY_INDEX[idx]
        self.current = idx
        layer = "Fn + " if self.layer == "fn" else ""
        self.key_title.setText(f"{layer}{k.label}")
        self.editor.setEnabled(True)
        self.editor.load(self._layer_map().get(idx, P.KeyAction.default()))

    def _edited(self):
        if self.current is None:
            return
        a = self.editor.action()
        m = self._layer_map()
        if a.kind == "default":
            m.pop(self.current, None)
        else:
            m[self.current] = a
        if a.kind == "host" and ":" in a.text:
            kind, _, target = a.text.partition(":")
            self.ctx.profile.host_actions[a.a] = HostAction(kind, target)
        self.dirty[self.layer] = True
        self.ctx.save()
        self._refresh_badges()

    def _refresh_badges(self):
        self.view.set_badges({i: describe(a, self.ctx) for i, a in self._layer_map().items()})
        self.apply_btn.setText("Apply to keyboard" + (" •" if any(self.dirty.values()) else ""))

    def _reset_layer(self):
        self._layer_map().clear()
        self.dirty[self.layer] = True
        self.ctx.save()
        self._refresh_badges()
        if self.current is not None:
            self._key_clicked(self.current)

    def apply(self):
        base = dict(self.ctx.profile.keymap_base)
        fn = dict(self.ctx.profile.keymap_fn)

        def job(kb):
            kb.set_keymap(base, fn_layer=False)
            kb.set_keymap(fn, fn_layer=True)
        self.dirty = {"base": False, "fn": False}
        self._refresh_badges()
        self.ctx.run("Key mapping", job)

    def refresh(self):
        self.editor.refresh_macros()
        self._refresh_badges()
