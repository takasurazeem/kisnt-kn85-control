"""Host-driven live lighting: music visualiser, screen sync, animations.

These are the driver's "Music Rhythm" and "Real-time Lighting" features: the
PC renders every frame and streams it to the keyboard (USB). Over 2.4 GHz the
receiver accepts a compact 21-band spectrum frame instead.
"""

from __future__ import annotations

import colorsys
import math
import time

import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QGuiApplication
from PySide6.QtMultimedia import QAudioFormat, QAudioSource, QMediaDevices
from PySide6.QtWidgets import (QButtonGroup, QComboBox, QFormLayout, QHBoxLayout, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from ...keys import KN85_KEYS
from ..keyboard_view import KeyboardView
from ..widgets import Card, LabeledSlider, hint, page_header

BANDS = 21
X0, X1 = 48, 751
Y0, Y1 = 25, 282

SCHEMES = ["Green / yellow / red", "Rainbow", "Reverse rainbow", "Cream & orange", "Ice", "White"]


def _key_band(k) -> int:
    cx = k.x + k.w / 2
    return max(0, min(BANDS - 1, int((cx - X0) / (X1 - X0) * BANDS)))


def _key_height(k) -> float:
    """0 at the bottom row, 1 at the top row."""
    cy = k.y + k.h / 2
    return 1 - (cy - Y0) / (Y1 - Y0)


def _scheme_color(scheme: int, band: int, level: float) -> tuple[float, float, float]:
    if scheme == 0:
        h = 0.33 * (1 - min(1.0, level))
        return colorsys.hsv_to_rgb(h, 1, 1)
    if scheme == 1:
        return colorsys.hsv_to_rgb(band / BANDS * 0.85, 1, 1)
    if scheme == 2:
        return colorsys.hsv_to_rgb((1 - band / BANDS) * 0.85, 1, 1)
    if scheme == 3:
        return (1.0, 0.47, 0.18) if level > 0.6 else (1.0, 0.85, 0.65)
    if scheme == 4:
        return (0.3 + 0.5 * level, 0.7 + 0.3 * level, 1.0)
    return (1.0, 1.0, 1.0)


class AudioAnalyzer:
    def __init__(self):
        self.source: QAudioSource | None = None
        self.io = None
        self.buf = np.zeros(4096, dtype=np.float32)
        self.fmt: QAudioFormat | None = None
        self.peak = 1e-3

    @staticmethod
    def devices():
        return QMediaDevices.audioInputs()

    def start(self, device) -> None:
        self.stop()
        fmt = device.preferredFormat()
        fmt.setChannelCount(1)
        if not device.isFormatSupported(fmt):
            fmt = device.preferredFormat()
        self.fmt = fmt
        self.source = QAudioSource(device, fmt)
        self.source.setBufferSize(8192)
        self.io = self.source.start()
        if self.io:
            self.io.readyRead.connect(self._read)

    def stop(self) -> None:
        if self.source:
            self.source.stop()
        self.source, self.io = None, None

    def _read(self):
        if not self.io or not self.fmt:
            return
        raw = bytes(self.io.readAll().data())
        sf = self.fmt.sampleFormat()
        if sf == QAudioFormat.Int16:
            a = np.frombuffer(raw[: len(raw) // 2 * 2], dtype=np.int16).astype(np.float32) / 32768
        elif sf == QAudioFormat.Int32:
            a = np.frombuffer(raw[: len(raw) // 4 * 4], dtype=np.int32).astype(np.float32) / 2**31
        elif sf == QAudioFormat.Float:
            a = np.frombuffer(raw[: len(raw) // 4 * 4], dtype=np.float32)
        else:  # UInt8
            a = (np.frombuffer(raw, dtype=np.uint8).astype(np.float32) - 128) / 128
        ch = max(1, self.fmt.channelCount())
        if ch > 1:
            a = a[: len(a) // ch * ch].reshape(-1, ch).mean(axis=1)
        if len(a):
            self.buf = np.concatenate([self.buf, a])[-4096:]

    def bands(self, sensitivity: float) -> np.ndarray:
        rate = self.fmt.sampleRate() if self.fmt else 48000
        win = self.buf[-2048:] * np.hanning(2048)
        mag = np.abs(np.fft.rfft(win))
        freqs = np.fft.rfftfreq(2048, 1 / rate)
        edges = np.geomspace(40, 16000, BANDS + 1)
        out = np.zeros(BANDS, dtype=np.float32)
        for i in range(BANDS):
            m = (freqs >= edges[i]) & (freqs < edges[i + 1])
            out[i] = mag[m].mean() if m.any() else 0
        out = np.log1p(out * 4)
        self.peak = max(self.peak * 0.995, float(out.max()), 1e-3)
        return np.clip(out / self.peak * sensitivity, 0, 1)


class LivePage(QWidget):
    def __init__(self, ctx):
        super().__init__()
        self.ctx = ctx
        self.audio = AudioAnalyzer()
        self.levels = np.zeros(BANDS, dtype=np.float32)
        self.running = False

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
            "Live effects",
            "Music rhythm and real-time lighting rendered by your computer and streamed to the "
            "keyboard (best over the USB cable)."))

        self.view = KeyboardView(mode="colors")
        self.view.setEnabled(False)
        prev = Card("Preview")
        prev.add(self.view)
        root.addWidget(prev)

        modes = QHBoxLayout()
        self.mode_group = QButtonGroup(self)
        for i, name in enumerate(["Music visualiser", "Screen sync", "Rainbow wave"]):
            b = QPushButton(name)
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.setChecked(i == 0)
            self.mode_group.addButton(b, i)
            modes.addWidget(b)
        modes.addStretch(1)
        self.start_btn = QPushButton("Start")
        self.start_btn.setObjectName("Primary")
        self.start_btn.setMinimumWidth(120)
        self.start_btn.clicked.connect(self.toggle)
        modes.addWidget(self.start_btn)
        root.addLayout(modes)

        opts = Card("Options")
        form = QFormLayout()
        self.device = QComboBox()
        self._fill_devices()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self._fill_devices)
        drow = QHBoxLayout()
        drow.addWidget(self.device, 1)
        drow.addWidget(refresh)
        form.addRow("Audio input", drow)
        self.scheme = QComboBox()
        self.scheme.addItems(SCHEMES)
        form.addRow("Colours", self.scheme)
        opts.add(form)
        self.sens = LabeledSlider("Sensitivity", 2, 30, 12, lambda v: f"{v / 10:.1f}×")
        self.speed = LabeledSlider("Animation speed", 1, 20, 6)
        self.fps = LabeledSlider("Frame rate", 5, 30, 25, lambda v: f"{v} fps")
        for w in (self.sens, self.speed, self.fps):
            opts.add(w)
        self.fps.valueChanged.connect(self._fps_changed)
        opts.add(hint(
            "Tip: to visualise what is playing (not your microphone) pick a “Monitor of …” input on "
            "Linux, “Stereo Mix” on Windows, or a loopback device such as BlackHole on macOS. "
            "Screen sync may show black on some Wayland desktops."))
        root.addWidget(opts)
        root.addStretch(1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._frame)
        self.preview_timer = QTimer(self, interval=50)
        self.preview_timer.timeout.connect(lambda: self._frame(preview_only=True))
        self.preview_timer.start()

    def _fill_devices(self):
        self.device.clear()
        default = QMediaDevices.defaultAudioInput()
        for d in AudioAnalyzer.devices():
            self.device.addItem(d.description(), d)
            if d.id() == default.id():
                self.device.setCurrentIndex(self.device.count() - 1)

    def toggle(self):
        if self.running:
            self.stop()
        else:
            self.start()

    def start(self):
        if not self.ctx.worker.is_connected:
            self.ctx.toast("Connect the keyboard first", error=True)
            return
        if self.mode_group.checkedId() == 0:
            dev = self.device.currentData()
            if dev is None:
                self.ctx.toast("No audio input found", error=True)
                return
            self.audio.start(dev)
        if self.mode_group.checkedId() == 1 and self._grab_screen() is None:
            self.ctx.toast("Screen sync can't capture this desktop. Wayland sessions block screen "
                           "capture for apps; it works on X11, Windows and macOS.", error=True)
            return
        self.running = True
        self.start_btn.setText("Stop")
        self.timer.start(int(1000 / self.fps.value()))

    def _fps_changed(self, v):
        if self.running:
            self.timer.setInterval(int(1000 / v))

    def stop(self):
        self.running = False
        self.timer.stop()
        self.audio.stop()
        self.start_btn.setText("Start")
        self.ctx.restore_lighting()

    # -- rendering --------------------------------------------------------------
    def _render(self) -> dict[int, tuple[int, int, int]]:
        mode = self.mode_group.checkedId()
        t = time.monotonic() * self.speed.value() / 6
        cols: dict[int, tuple[int, int, int]] = {}
        if mode == 0:
            if self.running and self.audio.source:
                target = self.audio.bands(self.sens.value() / 10)
            else:
                target = np.array([0.5 + 0.45 * math.sin(t * 2 + i * 0.5) for i in range(BANDS)]) * 0.8
            self.levels = np.maximum(target, self.levels * 0.82)
            sch = self.scheme.currentIndex()
            for k in KN85_KEYS:
                b = _key_band(k)
                lv = float(self.levels[b])
                h = _key_height(k)
                on = h <= lv + 0.02
                if on:
                    r, g, bl = _scheme_color(sch, b, h if sch == 0 else lv)
                    cols[k.index] = (int(r * 255), int(g * 255), int(bl * 255))
                else:
                    cols[k.index] = (6, 6, 10)
        elif mode == 1:
            cols = self._screen_colors()
        else:
            for k in KN85_KEYS:
                r, g, b = colorsys.hsv_to_rgb((k.x / 800 + k.y / 1200 - t * 0.2) % 1, 1, 1)
                cols[k.index] = (int(r * 255), int(g * 255), int(b * 255))
        return cols

    @staticmethod
    def _grab_screen():
        """Downscaled screenshot, or None where the desktop forbids capture
        (e.g. Wayland, where Qt's grabWindow returns an empty image)."""
        scr = QGuiApplication.primaryScreen()
        if not scr:
            return None
        pm = scr.grabWindow(0)
        if pm.isNull() or pm.width() < 2 or pm.height() < 2:
            return None
        img = pm.toImage().scaled(32, 12, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return None if img.isNull() or img.width() != 32 or img.height() != 12 else img

    def _screen_colors(self):
        cols = {}
        img = self._grab_screen()
        if img is None:
            return {k.index: (0, 0, 0) for k in KN85_KEYS}
        for k in KN85_KEYS:
            x = min(31, int((k.x + k.w / 2 - X0) / (X1 - X0) * 32))
            y = min(11, int((k.y + k.h / 2 - Y0) / (Y1 - Y0) * 12))
            c = img.pixelColor(max(0, x), max(0, y))
            h, s, v, _ = c.getHsvF()
            s = min(1.0, s * 1.4)             # punchier on LEDs
            r, g, b = colorsys.hsv_to_rgb(max(0.0, h), s, v)
            cols[k.index] = (int(r * 255), int(g * 255), int(b * 255))
        return cols

    def _frame(self, preview_only: bool = False):
        if preview_only and (self.running or not self.isVisible()):
            return
        cols = self._render()
        self.view.set_colors(cols)
        if preview_only:
            return
        if self.ctx.worker.wired:
            self.ctx.worker.submit_frame(lambda kb, c=cols: kb.stream_frame(c))
        else:
            bands = [int(v * 255) for v in self.levels]
            self.ctx.worker.submit_frame(
                lambda kb, b=bands: kb.stream_music_wireless(self.scheme.currentIndex(), 0, 255, b))

    def refresh(self):
        pass
