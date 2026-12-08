"""Keyboard settings, reset and profiles."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtWidgets import (QButtonGroup, QCheckBox, QComboBox, QFileDialog, QFormLayout,
                               QHBoxLayout, QMessageBox, QPushButton, QScrollArea, QVBoxLayout,
                               QWidget)

from ... import __version__
from ... import protocol as P
from ...profile import Profile, config_dir
from ..widgets import Card, LabeledSlider, Toggle, hint, page_header

DEBOUNCE_HELP = {
    1: "≈2-3 ms wired · 5-6 ms 2.4 GHz",
    2: "≈5-6 ms wired · 7-9 ms 2.4 GHz",
    3: "≈8-9 ms wired · 10-12 ms 2.4 GHz",
    4: "≈13-14 ms wired · 15-17 ms 2.4 GHz",
    5: "≈17-18 ms wired · 19-21 ms 2.4 GHz",
}


class SettingsPage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        c = ctx.profile.config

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
        root.addWidget(page_header("Settings", "Keyboard behaviour, power saving and maintenance."))

        row = QHBoxLayout()
        row.setSpacing(16)
        games = Card("Game mode")
        self.win = Toggle("Disable the Windows / Command key")
        self.altf4 = Toggle("Disable Alt + F4")
        self.alttab = Toggle("Disable Alt + Tab")
        for cb, v in ((self.win, c.disable_win), (self.altf4, c.disable_alt_f4), (self.alttab, c.disable_alt_tab)):
            cb.setChecked(v)
            cb.toggled.connect(self._changed)
            games.add(cb)
        games.add(hint("Handy while gaming so a stray key press does not minimise the game."))
        games.lay.addStretch(1)
        row.addWidget(games, 1)

        behave = Card("Behaviour")
        form = QFormLayout()
        self.fn = QComboBox()
        self.fn.addItem("Momentary (hold Fn)", False)
        self.fn.addItem("Toggle (tap Fn to switch layers)", True)
        self.fn.setCurrentIndex(1 if c.fn_toggle else 0)
        self.fn.currentIndexChanged.connect(self._changed)
        form.addRow("Fn key", self.fn)
        self.sleep = QComboBox()
        self.sleep.addItems(P.SLEEP_OPTIONS)
        self.sleep.setCurrentIndex(c.sleep)
        self.sleep.currentIndexChanged.connect(self._changed)
        form.addRow("Sleep after", self.sleep)
        behave.add(form)
        self.debounce = LabeledSlider("Key response time (debounce)", 1, 5, c.debounce,
                                      lambda v: f"Level {v}  ·  {DEBOUNCE_HELP[v]}")
        self.debounce.valueChanged.connect(self._changed)
        behave.add(self.debounce)
        behave.add(hint("Lower is faster. If a key chatters (types twice), raise the level."))
        behave.lay.addStretch(1)
        row.addWidget(behave, 1)
        root.addLayout(row)

        row2 = QHBoxLayout()
        row2.setSpacing(16)
        conn = Card("Connection")
        self.conn_group = QButtonGroup(self)
        crow = QHBoxLayout()
        for i, (kind, label) in enumerate([(None, "Automatic"), ("wired", "USB cable"), ("wireless", "2.4 GHz")]):
            b = QPushButton(label)
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.setChecked(i == 0)
            self.conn_group.addButton(b, i)
            crow.addWidget(b)
        crow.addStretch(1)
        self.conn_group.idClicked.connect(
            lambda i: ctx.worker.prefer([None, "wired", "wireless"][i]))
        conn.add(crow)
        conn.add(hint("Bluetooth mode cannot be configured (the firmware only accepts settings over USB or "
                      "the 2.4 GHz receiver). Put the keyboard in USB or 2.4 GHz mode to change settings."))
        sync = QPushButton("Send everything to the keyboard")
        sync.setToolTip("Re-upload lighting, key mapping, macros and settings from this profile")
        sync.clicked.connect(ctx.sync_all)
        conn.add(sync)
        conn.lay.addStretch(1)
        row2.addWidget(conn, 1)

        prof = Card("Profile")
        prow = QHBoxLayout()
        exp = QPushButton("Export…")
        exp.clicked.connect(self._export)
        imp = QPushButton("Import…")
        imp.clicked.connect(self._import)
        prow.addWidget(exp)
        prow.addWidget(imp)
        prow.addStretch(1)
        prof.add(prow)
        where = str(config_dir()).replace(str(Path.home()), "~", 1)
        self.where_label = hint(f"Your settings are saved automatically in {where}")
        prof.add(self.where_label)
        prof.lay.addStretch(1)
        row2.addWidget(prof, 1)
        root.addLayout(row2)

        power = Card("Optimization")
        saving = ctx.profile.power_backup is not None
        prow2 = QHBoxLayout()
        self.power_btn = QPushButton("Restore previous lighting" if saving else "Lowest power")
        self.power_btn.setObjectName("" if saving else "Primary")
        self.power_btn.setToolTip("Turn every LED off and put the keyboard to sleep after 1 minute idle"
                                  if not saving else "Bring back the lighting and sleep timer you had before")
        self.power_btn.clicked.connect(lambda: ctx.power_saver(not saving))
        prow2.addWidget(self.power_btn)
        prow2.addStretch(1)
        power.add(prow2)
        if saving:
            power.add(hint("Lowest power is on: lights are off and the keyboard sleeps after 1 minute "
                           "idle. Choosing a lighting effect or sleep timer yourself also works."))
        else:
            power.add(hint("Turns all lighting off (effects, per-key colours and live effects) and sets the "
                           "keyboard to sleep after 1 minute idle, the shortest timer it supports. "
                           "Your current lighting is remembered so you can restore it."))
        self.never_warn = power.add(hint("⚠ Sleep is set to Never: on 2.4 GHz the keyboard stays awake "
                                         "and lit all night, which drains the battery quickly."))
        self.never_warn.setVisible(c.sleep == 0)
        root.addWidget(power)

        danger = Card("Reset")
        drow = QHBoxLayout()
        reset = QPushButton("Reset keyboard")
        reset.setObjectName("Danger")
        reset.clicked.connect(lambda: self._reset(False))
        factory = QPushButton("Factory reset")
        factory.setObjectName("Danger")
        factory.clicked.connect(lambda: self._reset(True))
        drow.addWidget(reset)
        drow.addWidget(factory)
        drow.addStretch(1)
        danger.add(drow)
        danger.add(hint("Reset restores the default key mapping, lighting and settings. Factory reset also "
                        "erases all macros and this app's saved profile."))
        root.addWidget(danger)

        about = Card("About")
        about.add(hint(f"Kisnt Control {__version__} · an independent, open-source configurator for the "
                       "Kisnt KN85. Not affiliated with Kisnt / Shenzhen Youwei Technology."))
        root.addWidget(about)
        root.addStretch(1)

    def config(self) -> P.Config:
        return P.Config(
            disable_win=self.win.isChecked(),
            disable_alt_f4=self.altf4.isChecked(),
            disable_alt_tab=self.alttab.isChecked(),
            fn_toggle=bool(self.fn.currentData()),
            sleep=self.sleep.currentIndex(),
            debounce=self.debounce.value(),
        )

    def _changed(self, *_):
        cfg = self.config()
        self.never_warn.setVisible(cfg.sleep == 0)
        self.ctx.profile.config = cfg
        self.ctx.save()
        self.ctx.run("Settings", lambda kb: kb.set_config(cfg), quiet=True)

    def _reset(self, factory: bool):
        what = "Factory reset" if factory else "Reset keyboard"
        msg = ("This restores the default key mapping, lighting and settings"
               + (" and erases all macros and your saved profile." if factory else "."))
        if QMessageBox.question(self, what, msg + "\n\nContinue?") != QMessageBox.Yes:
            return
        self.ctx.reset(factory)

    def _export(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export profile", "kn85-profile.json", "Profile (*.json)")
        if path:
            Path(path).write_text(json.dumps(self.ctx.profile.to_json(), indent=2))
            self.ctx.toast("Profile exported")

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import profile", "", "Profile (*.json)")
        if not path:
            return
        try:
            prof = Profile.from_json(json.loads(Path(path).read_text()))
        except Exception as e:
            self.ctx.toast(f"Could not read profile: {e}", error=True)
            return
        self.ctx.replace_profile(prof)

    def refresh(self):
        pass
