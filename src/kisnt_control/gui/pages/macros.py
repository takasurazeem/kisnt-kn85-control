"""Onboard macros (stored on the keyboard, up to 100)."""

from __future__ import annotations

import time

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QHBoxLayout, QHeaderView,
                               QInputDialog, QListWidget, QProgressBar, QPushButton, QSpinBox,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from ... import protocol as P
from ...keys import USAGE_NAMES
from .. import qtkeys
from ..widgets import Card, Toggle, hint, page_header

MOUSE_NAMES = {1: "Left button", 2: "Right button", 4: "Middle button", 8: "Back button", 16: "Forward button"}


class RecordButton(QPushButton):
    """While checked, captures key presses/releases with timing."""

    def __init__(self, page):
        super().__init__("●  Record")
        self.page = page
        self.setCheckable(True)
        self._last = None
        self._held: set[int] = set()
        self.toggled.connect(self._toggled)

    def _toggled(self, on):
        self.setText("■  Stop recording (press keys now)" if on else "●  Record")
        self._last = time.monotonic()
        self._held.clear()
        if on:
            self.setFocus()

    def _event(self, ev, down: bool):
        if not self.isChecked() or ev.isAutoRepeat():
            return
        usage = qtkeys.usage_for_event(ev)
        if usage is None:
            return
        if not down and usage not in self._held:
            return
        (self._held.add if down else self._held.discard)(usage)
        now = time.monotonic()
        if self.page.record_delays.isChecked() and self.page.events_cache:
            self.page.events_cache[-1].delay_ms = max(P.MIN_DELAY_MS, int((now - self._last) * 1000))
        self._last = now
        self.page.add_event(P.MacroEvent("key", usage, down, self.page.default_delay.value()))

    def keyPressEvent(self, ev):  # noqa: N802
        if self.isChecked():
            self._event(ev, True)
        else:
            super().keyPressEvent(ev)

    def keyReleaseEvent(self, ev):  # noqa: N802
        if self.isChecked():
            self._event(ev, False)
        else:
            super().keyReleaseEvent(ev)

    def focusOutEvent(self, ev):  # noqa: N802
        if self.isChecked():
            self.setChecked(False)
        super().focusOutEvent(ev)


class MacrosPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.events_cache: list[P.MacroEvent] = []
        root = QVBoxLayout(self)
        root.setContentsMargins(28, 24, 28, 28)
        root.setSpacing(16)
        root.addWidget(page_header(
            "Macros",
            "Record key sequences that the keyboard plays back by itself, without software running. "
            "Assign a macro to a key on the Key mapping page."))

        row = QHBoxLayout()
        row.setSpacing(16)
        left = Card("Macros")
        self.list = QListWidget()
        self.list.currentRowChanged.connect(self._select)
        left.add(self.list)
        lb = QHBoxLayout()
        for text, fn in [("New", self._new), ("Rename", self._rename), ("Duplicate", self._dup),
                         ("Delete", self._delete)]:
            b = QPushButton(text)
            b.clicked.connect(fn)
            lb.addWidget(b)
        left.add(lb)
        self.mem = QProgressBar()
        self.mem.setTextVisible(True)
        self.mem.setFormat("Memory %p%")
        left.add(self.mem)
        row.addWidget(left, 1)

        right = Card("Actions")
        rec_row = QHBoxLayout()
        self.rec = RecordButton(self)
        self.rec.setObjectName("Primary")
        rec_row.addWidget(self.rec)
        self.record_delays = Toggle("Record real timing")
        self.record_delays.setChecked(True)
        rec_row.addWidget(self.record_delays)
        rec_row.addStretch(1)
        rec_row.addWidget(hint("Default delay"))
        self.default_delay = QSpinBox()
        self.default_delay.setRange(P.MIN_DELAY_MS, 60000)
        self.default_delay.setValue(20)
        self.default_delay.setSuffix(" ms")
        rec_row.addWidget(self.default_delay)
        right.add(rec_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(["Action", "Key / button", "Delay after (ms)"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed)
        self.table.itemChanged.connect(self._item_changed)
        right.add(self.table)

        tools = QHBoxLayout()
        self.mouse_combo = QComboBox()
        for v, n in MOUSE_NAMES.items():
            self.mouse_combo.addItem(n, v)
        add_click = QPushButton("Add mouse click")
        add_click.clicked.connect(self._add_click)
        type_text = QPushButton("Type text…")
        type_text.clicked.connect(self._type_text)
        up = QPushButton("Move up")
        up.clicked.connect(lambda: self._move(-1))
        down = QPushButton("Move down")
        down.clicked.connect(lambda: self._move(1))
        delete = QPushButton("Delete")
        delete.clicked.connect(self._del_rows)
        clear = QPushButton("Clear")
        clear.clicked.connect(self._clear)
        for w in (up, down, delete, clear):
            tools.addWidget(w)
        tools.addStretch(1)
        right.add(tools)
        tools2 = QHBoxLayout()
        for w in (self.mouse_combo, add_click, type_text):
            tools2.addWidget(w)
        tools2.addStretch(1)
        right.add(tools2)
        row.addWidget(right, 3)
        root.addLayout(row, 1)

        bottom = QHBoxLayout()
        bottom.addWidget(hint("Macros are uploaded together; the keyboard keeps them across power cycles."))
        bottom.addStretch(1)
        upload = QPushButton("Upload macros to keyboard")
        upload.setObjectName("Primary")
        upload.clicked.connect(self.apply)
        bottom.addWidget(upload)
        root.addLayout(bottom)
        self._reload_list()

    # -- list management -------------------------------------------------------
    @property
    def macros(self) -> list[P.Macro]:
        return self.ctx.profile.macros

    def _reload_list(self, select: int | None = None):
        self.list.blockSignals(True)
        self.list.clear()
        for i, m in enumerate(self.macros):
            self.list.addItem(f"{i + 1}.  {m.name}   ·  {len(m.events)} events")
        self.list.blockSignals(False)
        if self.macros:
            self.list.setCurrentRow(select if select is not None else max(0, self.list.currentRow()))
        else:
            self._select(-1)
        self._update_mem()

    def _update_mem(self):
        self.mem.setValue(min(100, int(P.macro_memory_used(self.macros) * 100)))

    def _cur(self) -> P.Macro | None:
        r = self.list.currentRow()
        return self.macros[r] if 0 <= r < len(self.macros) else None

    def _new(self):
        if len(self.macros) >= P.MACRO_SLOTS:
            self.ctx.toast("The keyboard holds at most 100 macros")
            return
        self.macros.append(P.Macro(f"Macro {len(self.macros) + 1}"))
        self.ctx.save()
        self._reload_list(len(self.macros) - 1)

    def _rename(self):
        m = self._cur()
        if not m:
            return
        name, ok = QInputDialog.getText(self, "Rename macro", "Name", text=m.name)
        if ok and name.strip():
            m.name = name.strip()
            self.ctx.save()
            self._reload_list(self.list.currentRow())

    def _dup(self):
        m = self._cur()
        if not m:
            return
        self.macros.append(P.Macro(m.name + " copy", [P.MacroEvent(**vars(e)) for e in m.events]))
        self.ctx.save()
        self._reload_list(len(self.macros) - 1)

    def _delete(self):
        r = self.list.currentRow()
        if r < 0:
            return
        del self.macros[r]
        # keep key assignments pointing at the right macro
        for layer in (self.ctx.profile.keymap_base, self.ctx.profile.keymap_fn):
            for slot, a in list(layer.items()):
                if a.kind == "macro":
                    if a.a == r:
                        del layer[slot]
                    elif a.a > r:
                        layer[slot] = P.KeyAction.macro(a.a - 1, a.b, a.c)
        self.ctx.save()
        self._reload_list(max(0, r - 1))

    # -- events -------------------------------------------------------------
    def _select(self, row):
        m = self._cur()
        self.events_cache = m.events if m else []
        self.table.setEnabled(m is not None)
        self.rec.setEnabled(m is not None)
        self._fill_table()

    def _fill_table(self):
        self.table.blockSignals(True)
        self.table.setRowCount(len(self.events_cache))
        for r, ev in enumerate(self.events_cache):
            act = ("Press" if ev.down else "Release")
            name = (USAGE_NAMES.get(ev.code, f"0x{ev.code:02X}") if ev.kind == "key"
                    else MOUSE_NAMES.get(ev.code, "Mouse"))
            a = QTableWidgetItem(("⬇ " if ev.down else "⬆ ") + act)
            b = QTableWidgetItem(name)
            for it in (a, b):
                it.setFlags(it.flags() & ~Qt.ItemIsEditable)
            c = QTableWidgetItem(str(ev.delay_ms))
            self.table.setItem(r, 0, a)
            self.table.setItem(r, 1, b)
            self.table.setItem(r, 2, c)
        self.table.blockSignals(False)
        self.table.scrollToBottom()
        self._update_mem()

    def add_event(self, ev: P.MacroEvent):
        if self._cur() is None:
            return
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if rows and not self.rec.isChecked():
            self.events_cache.insert(rows[-1] + 1, ev)
        else:
            self.events_cache.append(ev)
        self._fill_table()
        self._commit()

    def _commit(self):
        self.ctx.save()
        r = self.list.currentRow()
        it = self.list.item(r)
        m = self._cur()
        if it and m:
            it.setText(f"{r + 1}.  {m.name}   ·  {len(m.events)} events")

    def _item_changed(self, item):
        if item.column() != 2:
            return
        try:
            v = max(P.MIN_DELAY_MS, min(65535, int(item.text())))
        except ValueError:
            v = self.events_cache[item.row()].delay_ms
        self.events_cache[item.row()].delay_ms = v
        self.table.blockSignals(True)
        item.setText(str(v))
        self.table.blockSignals(False)
        self._commit()

    def _add_click(self):
        b = self.mouse_combo.currentData()
        d = self.default_delay.value()
        self.add_event(P.MacroEvent("mouse", b, True, d))
        self.add_event(P.MacroEvent("mouse", b, False, d))

    def _type_text(self):
        text, ok = QInputDialog.getMultiLineText(self, "Type text", "Text to type (US layout):")
        if not ok or not text:
            return
        d = self.default_delay.value()
        skipped = 0
        for ch in text:
            u = qtkeys.char_to_usage(ch)
            if not u:
                skipped += 1
                continue
            usage, shift = u
            if shift:
                self.events_cache.append(P.MacroEvent("key", 0xE1, True, P.MIN_DELAY_MS))
            self.events_cache.append(P.MacroEvent("key", usage, True, P.MIN_DELAY_MS))
            self.events_cache.append(P.MacroEvent("key", usage, False, d if not shift else P.MIN_DELAY_MS))
            if shift:
                self.events_cache.append(P.MacroEvent("key", 0xE1, False, d))
        self._fill_table()
        self._commit()
        if skipped:
            self.ctx.toast(f"{skipped} character(s) have no US-layout key and were skipped")

    def _move(self, delta):
        rows = sorted({i.row() for i in self.table.selectedIndexes()})
        if len(rows) != 1:
            return
        r = rows[0]
        n = r + delta
        if 0 <= n < len(self.events_cache):
            ev = self.events_cache
            ev[r], ev[n] = ev[n], ev[r]
            self._fill_table()
            self.table.selectRow(n)
            self._commit()

    def _del_rows(self):
        rows = sorted({i.row() for i in self.table.selectedIndexes()}, reverse=True)
        for r in rows:
            del self.events_cache[r]
        self._fill_table()
        self._commit()

    def _clear(self):
        self.events_cache.clear()
        self._fill_table()
        self._commit()

    def apply(self):
        macros = [P.Macro(m.name, list(m.events)) for m in self.macros]
        try:
            P.macro_wired_payload(macros)
        except ValueError as e:
            self.ctx.toast(str(e), error=True)
            return
        self.ctx.run("Macros", lambda kb: kb.set_macros(macros))

    def refresh(self):
        self._reload_list(self.list.currentRow() if self.list.currentRow() >= 0 else None)
