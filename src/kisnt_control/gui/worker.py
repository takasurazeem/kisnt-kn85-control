"""Background thread that owns the keyboard connection."""

from __future__ import annotations

import queue
import threading
import time
import traceback
from typing import Callable

from PySide6.QtCore import QObject, QThread, Signal

from .. import bt_battery
from ..device import Keyboard
from ..transport import DeviceError, find_devices

Job = Callable[[Keyboard], object]


class DeviceWorker(QObject):
    connected = Signal(str, str)          # kind, label
    disconnected = Signal()
    jobFinished = Signal(str, bool, str)  # name, ok, message
    busyChanged = Signal(bool)
    # percent (-1 = unknown), charging, source: "wired" | "wireless" | "bluetooth" | "none"
    battery = Signal(int, bool, str)
    hostEvent = Signal(int)               # custom-function key id
    keyboardAwake = Signal(bool)

    BATTERY_INTERVAL = 10.0               # seconds between battery reads

    def __init__(self):
        super().__init__()
        self._q: queue.Queue[tuple[str, Job] | None] = queue.Queue()
        self._frame_lock = threading.Lock()
        self._frame: Job | None = None
        self._kb: Keyboard | None = None
        self._stop = False
        self._prefer: str | None = None
        self._last_battery: tuple[int, bool, str] | None = None
        self.thread = QThread()
        self.moveToThread(self.thread)
        self.thread.started.connect(self._run)

    # -- API used from the UI thread ----------------------------------------
    def start(self) -> None:
        self.thread.start()

    def stop(self) -> None:
        self._stop = True
        self._q.put(None)
        self.thread.quit()
        self.thread.wait(3000)

    def submit(self, name: str, job: Job) -> None:
        self._q.put((name, job))

    def submit_frame(self, job: Job) -> None:
        """Live frames: only the newest pending frame is kept."""
        with self._frame_lock:
            self._frame = job

    def prefer(self, kind: str | None) -> None:
        self._prefer = kind
        self.submit("reconnect", lambda kb: None)
        self._drop()

    @property
    def is_connected(self) -> bool:
        return self._kb is not None

    @property
    def wired(self) -> bool:
        return bool(self._kb and self._kb.wired)

    # -- thread body ---------------------------------------------------------
    def _drop(self) -> None:
        self._last_battery = None
        kb, self._kb = self._kb, None
        if kb:
            try:
                kb.close()
            except Exception:
                pass
            self.disconnected.emit()

    def _try_connect(self) -> None:
        try:
            devices = find_devices()
        except Exception:
            return
        if self._prefer:
            devices = [d for d in devices if d.kind == self._prefer] or devices
        if not devices:
            return
        try:
            self._kb = Keyboard(devices[0])
        except DeviceError:
            self._kb = None
            return
        self._last_battery = None
        self.connected.emit(self._kb.found.kind, self._kb.connection)

    def _still_present(self) -> bool:
        if not self._kb:
            return False
        try:
            return any(d.path == self._kb.found.path for d in find_devices())
        except Exception:
            return True

    def _emit_battery(self) -> None:
        """Ask the keyboard over the cable or receiver. Neither reports a level, so also look
        for it on Bluetooth: the receiver can stay plugged in while the board is in BT mode."""
        try:
            pct, charging, source = None, False, "none"
            if self._kb is not None:
                pct, charging = self._kb.power_status()
                source = "wired" if self._kb.wired else "wireless"
            if pct is None:
                bt = bt_battery.read()
                if bt is not None:
                    pct, source = bt, "bluetooth"
            reading = (-1 if pct is None else pct, charging, source)
        except Exception:
            return
        if reading != self._last_battery:
            self._last_battery = reading
            self.battery.emit(*reading)

    def _run(self) -> None:
        last_scan = 0.0
        last_batt = 0.0
        batt_kb = None
        while not self._stop:
            now = time.monotonic()
            if now - last_scan > 1.5:
                last_scan = now
                if self._kb is None:
                    self._try_connect()
                elif not self._still_present():
                    self._drop()

            # housekeeping: battery and key notifications
            if self._kb is not batt_kb:           # connection changed: read right away
                batt_kb, last_batt = self._kb, 0.0
            if now - last_batt > self.BATTERY_INTERVAL:
                last_batt = now
                self._emit_battery()
            if self._kb is not None:
                try:
                    ev = self._kb.poll_event()
                    if ev:
                        kind, val = ev
                        if kind == "host":
                            self.hostEvent.emit(val)
                        else:
                            self.keyboardAwake.emit(kind == "online")
                            if kind == "online":
                                last_batt = 0.0   # read the battery right after waking
                except Exception:
                    pass

            # live frame first (latency matters), then queued jobs
            with self._frame_lock:
                frame, self._frame = self._frame, None
            if frame and self._kb is not None:
                try:
                    frame(self._kb)
                except Exception:
                    pass

            try:
                item = self._q.get(timeout=0.02 if frame else 0.1)
            except queue.Empty:
                continue
            if item is None:
                break
            name, job = item
            if name == "reconnect":
                continue
            if self._kb is None:
                self._try_connect()
            if self._kb is None:
                self.jobFinished.emit(name, False, "Keyboard not connected")
                continue
            self.busyChanged.emit(True)
            try:
                job(self._kb)
                self.jobFinished.emit(name, True, "")
            except DeviceError as e:
                self.jobFinished.emit(name, False, str(e))
            except OSError as e:
                self.jobFinished.emit(name, False, f"Connection lost: {e}")
                self._drop()
            except Exception as e:  # pragma: no cover - defensive
                traceback.print_exc()
                self.jobFinished.emit(name, False, str(e))
            finally:
                self.busyChanged.emit(False)
        self._drop()
