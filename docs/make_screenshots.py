"""Regenerate the README screenshots: `uv run python docs/make_screenshots.py`.

Renders every page offscreen with a demo profile in a temporary config folder,
so your saved settings are untouched and nothing is sent to the keyboard.
"""
import os
import sys
import tempfile
from pathlib import Path

os.environ["QT_QPA_PLATFORM"] = "offscreen"
os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()      # demo profile, not yours
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer
from kisnt_control import protocol as P
from kisnt_control.profile import Profile
from kisnt_control.gui.pages.perkey import PRESETS
from kisnt_control.gui import theme
from kisnt_control.gui import worker as W

# never talk to the keyboard while taking screenshots
W.DeviceWorker.start = lambda self: None

prof = Profile()
prof.effect = P.Effect(mode=11, colorful=True, brightness=5, speed=3)
prof.perkey = PRESETS["Rainbow"]()
ev = []
for u in (0x0B, 0x08, 0x0F, 0x0F, 0x12):      # "hello"
    ev += [P.MacroEvent("key", u, True, 12), P.MacroEvent("key", u, False, 25)]
prof.macros = [P.Macro("Type hello", ev), P.Macro("Copy & paste", [
    P.MacroEvent("key", 0xE0, True, 10), P.MacroEvent("key", 0x06, True, 10),
    P.MacroEvent("key", 0x06, False, 10), P.MacroEvent("key", 0xE0, False, 80),
    P.MacroEvent("key", 0xE0, True, 10), P.MacroEvent("key", 0x19, True, 10),
    P.MacroEvent("key", 0x19, False, 10), P.MacroEvent("key", 0xE0, False, 10)])]
prof.keymap_base = {39: P.KeyAction.key(0x52), 55: P.KeyAction.key(0x29),
                    115: P.KeyAction.consumer(0x00CD), 112: P.KeyAction.macro(0)}
prof.keymap_fn = {2: P.KeyAction.consumer(0x0192)}
prof.save()

from kisnt_control import app as A
out = str(Path(__file__).resolve().parent / "screenshots")
qa = QApplication([]); theme.apply(qa)
w = A.MainWindow(); w.resize(1360, 900); w.show()
w._set_status(True, "USB cable"); w.status_sub.setText("Ready")
names = ["lighting", "per-key-rgb", "key-mapping", "macros", "live-effects", "settings"]

def shoot(i):
    if i >= len(names):
        qa.quit(); return
    w.nav.button(i).click()
    if i == 1:
        w.pages[1].view.set_selection([39, 56, 57, 58])
    if i == 2:
        w.pages[2]._key_clicked(115)
    if i == 5:
        w.pages[5].where_label.setText("Your settings are saved automatically in ~/.config/kisnt-control")
    if i == 4:
        w.pages[4].device.clear(); w.pages[4].device.addItem("Monitor of Built-in Audio Analog Stereo")
    if i == 3:
        w.pages[3].list.setCurrentRow(0)
    def grab():
        w.grab().save(f"{out}/{names[i]}.png")
        print("saved", names[i])
        shoot(i + 1)
    QTimer.singleShot(900, grab)        # let preview animations run

QTimer.singleShot(500, lambda: shoot(0))
qa.exec()
