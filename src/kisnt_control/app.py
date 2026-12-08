"""Main window."""

from __future__ import annotations

import itertools
import sys
from dataclasses import asdict, replace

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QIcon, QPixmap, QPainter, QColor
from PySide6.QtWidgets import (QApplication, QButtonGroup, QFrame, QGraphicsOpacityEffect,
                               QHBoxLayout, QLabel, QMainWindow, QProgressBar, QPushButton,
                               QStackedWidget, QVBoxLayout, QWidget)

from . import __version__
from . import protocol as P
from .gui import theme
from .gui.pages.keymap import KeymapPage
from .gui.pages.lighting import LightingPage
from .gui.pages.live import LivePage
from .gui.pages.macros import MacrosPage
from .gui.pages.perkey import PerKeyPage
from .gui.pages.settings import SettingsPage
from .gui.worker import DeviceWorker
from .profile import Profile, config_dir

NAV = [
    ("Lighting", "✦"),
    ("Per-key RGB", "▦"),
    ("Key mapping", "⌨"),
    ("Macros", "⏺"),
    ("Live effects", "♫"),
    ("Settings", "⚙"),
]


class Toast(QLabel):
    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("Toast")
        self.setWordWrap(True)
        self.hide()
        self._eff = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._eff)
        self._anim = QPropertyAnimation(self._eff, b"opacity", self)
        self._anim.setDuration(250)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._timer = QTimer(self, singleShot=True)
        self._timer.timeout.connect(self._fade)

    def show_msg(self, text: str, error: bool = False):
        col = theme.DANGER if error else theme.OK
        self.setText(f"<span style='color:{col}'>●</span>&nbsp; {text}")
        self.adjustSize()
        self.setFixedWidth(min(460, max(240, self.sizeHint().width())))
        self.adjustSize()
        p = self.parentWidget()
        self.move(p.width() - self.width() - 24, p.height() - self.height() - 24)
        self.show()
        self.raise_()
        self._anim.stop()
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.start()
        self._timer.start(3500 if error else 2200)

    def _fade(self):
        self._anim.stop()
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.finished.connect(self.hide)
        self._anim.start()


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Kisnt Control")
        self.resize(1280, 860)
        self.setMinimumSize(1000, 680)
        self.profile = Profile.load()
        self._ids = itertools.count(1)
        self._callbacks: dict[str, tuple] = {}
        self._results: dict[str, object] = {}

        self.worker = DeviceWorker()
        self.worker.connected.connect(self._on_connected)
        self.worker.disconnected.connect(self._on_disconnected)
        self.worker.jobFinished.connect(self._on_job)
        self.worker.busyChanged.connect(self._on_busy)
        self.worker.battery.connect(self._on_battery)
        self.worker.hostEvent.connect(self._on_host_event)
        self.worker.keyboardAwake.connect(
            lambda awake: self.status_sub.setText("Keyboard awake" if awake else "Keyboard asleep"))

        central = QWidget()
        self.setCentralWidget(central)
        lay = QHBoxLayout(central)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        # sidebar
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(232)
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        sl.setSpacing(0)
        brand = QLabel("Kisnt Control")
        brand.setObjectName("Brand")
        sub = QLabel("KN85 configurator")
        sub.setObjectName("BrandSub")
        sl.addWidget(brand)
        sl.addWidget(sub)
        self.nav = QButtonGroup(self)
        for i, (name, icon) in enumerate(NAV):
            b = QPushButton(f"{icon}   {name}")
            b.setObjectName("NavButton")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.nav.addButton(b, i)
            sl.addWidget(b)
        sl.addStretch(1)

        card = QFrame()
        card.setObjectName("StatusCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(14, 12, 14, 12)
        top = QHBoxLayout()
        self.dot = QLabel("●")
        self.dot.setObjectName("StatusDot")
        self.status = QLabel("Searching…")
        self.status.setStyleSheet("font-weight: 700;")
        top.addWidget(self.dot)
        top.addWidget(self.status, 1)
        cl.addLayout(top)
        self.status_sub = QLabel("Plug in the cable or the 2.4 GHz receiver")
        self.status_sub.setObjectName("Hint")
        self.status_sub.setWordWrap(True)
        cl.addWidget(self.status_sub)
        self.batt = QProgressBar()
        self.batt.setRange(0, 100)
        self.batt.setFormat("Battery %p%")
        self.batt.setFixedHeight(16)
        self.batt.hide()
        cl.addWidget(self.batt)
        self.batt_note = QLabel()
        self.batt_note.setObjectName("Hint")
        self.batt_note.setWordWrap(True)
        self.batt_note.hide()
        cl.addWidget(self.batt_note)
        self.busy = QProgressBar()
        self.busy.setRange(0, 0)
        self.busy.setFixedHeight(4)
        self.busy.setTextVisible(False)
        self.busy.hide()
        cl.addWidget(self.busy)
        sl.addWidget(card)
        lay.addWidget(side)

        # pages
        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.pages = [LightingPage(self), PerKeyPage(self), KeymapPage(self), MacrosPage(self),
                      LivePage(self), SettingsPage(self)]
        for p in self.pages:
            self.stack.addWidget(p)
        self.nav.idClicked.connect(self._go)
        self.nav.button(0).setChecked(True)

        self.toast_w = Toast(central)
        self._set_status(False)
        self.worker.start()

    # -- context API used by pages ------------------------------------------
    def save(self) -> None:
        try:
            self.profile.save()
        except OSError as e:
            self.toast(f"Could not save settings: {e}", error=True)

    def toast(self, text: str, error: bool = False) -> None:
        self.toast_w.show_msg(text, error)

    def run(self, name: str, job, quiet: bool = False, on_result=None) -> None:
        if not self.worker.is_connected:
            if not quiet:
                self.toast("Saved. Connect the keyboard to apply.", error=False)
            return
        token = f"{name}#{next(self._ids)}"
        self._callbacks[token] = (name, quiet, on_result)

        def wrapped(kb, j=job, t=token):
            self._results[t] = j(kb)
        self.worker.submit(token, wrapped)

    def next_host_id(self) -> int:
        used = set(self.profile.host_actions)
        for layer in (self.profile.keymap_base, self.profile.keymap_fn):
            used |= {a.a for a in layer.values() if a.kind == "host"}
        return next(i for i in range(1, 256) if i not in used)

    def restore_lighting(self) -> None:
        p = self.profile
        if p.lighting_mode == "perkey" and p.perkey:
            colors, b = dict(p.perkey), p.perkey_brightness
            self.run("Restore lighting", lambda kb: kb.set_custom_colors(colors, b), quiet=True)
        else:
            e = p.effect
            self.run("Restore lighting", lambda kb: kb.set_effect(e), quiet=True)

    def sync_all(self) -> None:
        p = self.profile
        base, fn, macros, cfg = dict(p.keymap_base), dict(p.keymap_fn), list(p.macros), p.config

        def job(kb):
            kb.set_config(cfg)
            kb.set_macros(macros)
            kb.set_keymap(base, fn_layer=False)
            kb.set_keymap(fn, fn_layer=True)
        self.run("Full sync", job)
        self.restore_lighting()

    def reset(self, factory: bool) -> None:
        self.run("Factory reset" if factory else "Reset", lambda kb: kb.reset(factory))
        keep_macros = [] if factory else self.profile.macros
        prof = Profile()
        prof.macros = keep_macros
        self.replace_profile(prof, push=False)

    def power_saver(self, on: bool) -> None:
        """Lowest power: LEDs off and sleep after 1 minute. ``on=False`` restores the backup."""
        p = self.profile
        live = self.pages[4]
        if on:
            if getattr(live, "running", False):
                live.stop()
            if p.power_backup is None:
                p.power_backup = {
                    "effect": asdict(p.effect),
                    "lighting_mode": p.lighting_mode,
                    "sleep": p.config.sleep,
                }
            p.effect = replace(p.effect, mode=0)
            p.lighting_mode = "effect"
            p.config = replace(p.config, sleep=P.POWER_SAVER_SLEEP)
        else:
            b = p.power_backup or {}
            if "effect" in b:
                e = dict(b["effect"])
                e["color"] = tuple(e.get("color", (255, 0, 0)))
                p.effect = P.Effect(**e)
            p.lighting_mode = b.get("lighting_mode", p.lighting_mode)
            p.config = replace(p.config, sleep=int(b.get("sleep", p.config.sleep)))
            p.power_backup = None
        cfg = p.config
        self.replace_profile(p, push=False)
        self.run("Settings", lambda kb: kb.set_config(cfg), quiet=True)
        self.restore_lighting()
        if self.worker.is_connected:
            self.toast("Lowest power applied: lights off, sleep after 1 minute" if on
                       else "Previous lighting and sleep timer restored")

    def replace_profile(self, prof: Profile, push: bool = True) -> None:
        self.profile = prof
        self.save()
        idx = self.stack.currentIndex()
        for p in self.pages:
            self.stack.removeWidget(p)
            p.deleteLater()
        self.pages = [LightingPage(self), PerKeyPage(self), KeymapPage(self), MacrosPage(self),
                      LivePage(self), SettingsPage(self)]
        for p in self.pages:
            self.stack.addWidget(p)
        self.stack.setCurrentIndex(idx)
        if push:
            self.sync_all()

    # -- slots ----------------------------------------------------------------
    def _go(self, i: int):
        live = self.pages[4]
        if i != 4 and getattr(live, "running", False):
            pass  # keep live effects running in the background
        self.stack.setCurrentIndex(i)
        self.pages[i].refresh()

    def _set_status(self, ok: bool, label: str = ""):
        self.dot.setStyleSheet(f"color: {theme.OK if ok else theme.MUTED}; background: transparent;")
        self.status.setText(f"KN85 · {label}" if ok else "Not connected")
        if not ok:
            self.status_sub.setText("Plug in the cable or the 2.4 GHz receiver")
            self.batt.hide()
            self.batt_note.hide()

    def _on_connected(self, kind: str, label: str):
        self._set_status(True, label)
        self.status_sub.setText("Ready" if kind == "wired" else "Ready · wake the keyboard if it sleeps")
        self.batt.hide()          # shown once the first reading arrives
        self.batt_note.hide()
        for p in self.pages:
            p.refresh()

    def _on_disconnected(self):
        self._set_status(False)
        live = self.pages[4]
        if getattr(live, "running", False):
            live.stop()

    def _on_busy(self, busy: bool):
        self.busy.setVisible(busy)

    def _on_battery(self, pct: int, charging: bool, source: str):
        if source == "none":
            self.batt.hide()
            self.batt_note.hide()
            return
        if source == "bluetooth" and not self.worker.is_connected:
            # Not configurable over Bluetooth, but the OS reports the battery level.
            self.status_sub.setText("Connected over Bluetooth · settings need the cable "
                                    "or the 2.4 GHz receiver")
        if pct < 0:
            self.batt.hide()
            if source == "wired":
                self.batt_note.setText("On USB power · charging<br>"
                                       "Battery level is only reported over Bluetooth")
            else:
                self.batt_note.setText("Battery level is not reported over 2.4 GHz<br>"
                                       "Switch the keyboard to Bluetooth to see it")
            self.batt_note.show()
            return
        self.batt_note.hide()
        col = theme.OK if charging else theme.DANGER if pct <= 20 else theme.ACCENT
        self.batt.setStyleSheet(f"QProgressBar::chunk {{ background: {col}; border-radius: 5px; }}")
        label = "Charging · %p%" if charging else "Battery %p%"
        self.batt.setFormat(label + (" · Bluetooth" if source == "bluetooth" else ""))
        self.batt.setValue(pct)
        self.batt.show()

    def _on_job(self, token: str, ok: bool, msg: str):
        name, quiet, on_result = self._callbacks.pop(token, (token, True, None))
        result = self._results.pop(token, None)
        if ok:
            if on_result:
                on_result(result)
            if not quiet:
                self.toast(f"{name} applied")
        else:
            self.toast(f"{name} failed: {msg}", error=True)

    def _on_host_event(self, action_id: int):
        act = self.profile.host_actions.get(action_id)
        if not act or not act.target:
            return
        if act.kind == "url":
            url = act.target if "://" in act.target else "https://" + act.target
            QDesktopServices.openUrl(QUrl(url))
        else:
            QDesktopServices.openUrl(QUrl.fromLocalFile(act.target))

    def closeEvent(self, ev):  # noqa: N802
        live = self.pages[4]
        if getattr(live, "running", False):
            live.stop()
        self.worker.stop()
        super().closeEvent(ev)

    def resizeEvent(self, ev):  # noqa: N802
        super().resizeEvent(ev)
        if self.toast_w.isVisible():
            p = self.toast_w.parentWidget()
            self.toast_w.move(p.width() - self.toast_w.width() - 24, p.height() - self.toast_w.height() - 24)


def _app_icon() -> QIcon:
    pm = QPixmap(128, 128)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setBrush(QColor(theme.SURFACE_2))
    p.setPen(Qt.NoPen)
    p.drawRoundedRect(4, 4, 120, 120, 28, 28)
    caps = [theme.ACCENT, theme.CREAM, theme.CREAM, theme.GREY_CAP]
    for i, c in enumerate(caps):
        p.setBrush(QColor(c))
        x, y = 22 + (i % 2) * 44, 22 + (i // 2) * 44
        p.drawRoundedRect(x, y, 40, 40, 9, 9)
    p.end()
    return QIcon(pm)


def main() -> None:
    if "--cli" in sys.argv or (len(sys.argv) > 1 and sys.argv[1] in ("list", "effect", "off", "info")):
        from .cli import main as cli_main
        sys.exit(cli_main([a for a in sys.argv[1:] if a != "--cli"]))
    QApplication.setApplicationName("Kisnt Control")
    QApplication.setOrganizationName("kisnt-control")
    QApplication.setApplicationVersion(__version__)
    app = QApplication(sys.argv)
    app.setDesktopFileName("kisnt-control")
    theme.apply(app)
    app.setWindowIcon(_app_icon())
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
