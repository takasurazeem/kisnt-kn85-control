"""High-level KN85 API on top of either transport."""

from __future__ import annotations

import time
from typing import Sequence

from . import protocol as P
from .keys import KN85_KEYS
from .transport import (DeviceError, Found, WiredTransport, WirelessTransport,
                        find_devices, open_transport)

LED_SLOTS = [k.index for k in KN85_KEYS]


class Keyboard:
    def __init__(self, found: Found):
        self.found = found
        self.t = open_transport(found)

    # -- lifecycle ---------------------------------------------------------
    @classmethod
    def open(cls, prefer: str | None = None) -> "Keyboard":
        devices = find_devices()
        if prefer:
            devices = [d for d in devices if d.kind == prefer] or devices
        if not devices:
            raise DeviceError("No Kisnt KN85 found. Plug in the cable or the 2.4 GHz receiver.")
        return cls(devices[0])

    def close(self) -> None:
        self.t.close()

    @property
    def wired(self) -> bool:
        return isinstance(self.t, WiredTransport)

    @property
    def connection(self) -> str:
        return self.found.label

    # -- lighting ------------------------------------------------------------
    def set_effect(self, effect: P.Effect) -> None:
        rec = P.effect_record(effect)
        if self.wired:
            self.t.session(P.Wired.EFFECT, rec + bytes(P.PACKET - len(rec)), apply=True)
        else:
            self.t.write(P.wl_frame(P.Wireless.EFFECT, rec))

    def set_custom_colors(self, colors: dict[int, P.RGB], brightness: int = 5) -> None:
        """Per-key lighting. ``colors`` maps LED slot -> (r, g, b)."""
        mode = P.custom_mode_record(brightness)
        table = P.perkey_table(colors)
        if self.wired:
            self.t.session(P.Wired.EFFECT, mode + bytes(P.PACKET - len(mode)), apply=True)
            self.t.session(P.Wired.PERKEY, table, apply=True)
        else:
            self.t.write(P.wl_frame(P.Wireless.EFFECT, mode))
            self.t.frames(P.wl_table_frames(P.Wireless.PERKEY, table))

    def read_custom_colors(self) -> dict[int, P.RGB]:
        if not self.wired:
            raise DeviceError("Reading colours back is only supported over the USB cable.")
        cmd = P.command(P.Wired.READ_PERKEY, count=9)
        with self.t.lock:
            self.t.command(cmd)
            data = self.t.read_packets(9, cmd)
            self.t.command(P.command(P.Wired.END))
        return P.parse_perkey_table(data)

    # -- live (host driven) lighting ------------------------------------------
    def stream_frame(self, colors: dict[int, P.RGB]) -> None:
        """Push one live frame. Wired only; ~20-30 fps is achievable."""
        if not self.wired:
            raise DeviceError("Live lighting needs the USB cable.")
        t: WiredTransport = self.t  # type: ignore[assignment]
        with t.lock:
            t.command(P.command(P.Wired.REALTIME, count=8), delay=0.004)
            t.data(P.realtime_frame(colors, LED_SLOTS), delay=0.001)
            t.command(P.command(P.Wired.END), delay=0.004)

    def stream_music_wireless(self, fore: int, back: int, amplitude: int, bands: Sequence[int]) -> None:
        if self.wired:
            raise DeviceError("Use stream_frame() over USB.")
        self.t.write(P.wl_music_frame(fore, back, amplitude, bands), want_reply=False)

    # -- keymap ---------------------------------------------------------------
    def set_keymap(self, actions: dict[int, P.KeyAction], fn_layer: bool = False) -> None:
        table = P.keymap_table(actions)
        if self.wired:
            area = P.Wired.KEYMAP_FN if fn_layer else P.Wired.KEYMAP_BASE
            self.t.session(area, table, apply=True)
        else:
            cmd = P.Wireless.KEYMAP_FN if fn_layer else P.Wireless.KEYMAP_BASE
            self.t.frames(P.wl_table_frames(cmd, table))

    # -- macros ---------------------------------------------------------------
    def set_macros(self, macros: Sequence[P.Macro]) -> None:
        if self.wired:
            payload = P.macro_wired_payload(macros)
            self.t.session(P.Wired.MACROS, payload, begin=P.Wired.BEGIN_MACROS, gap=0.03)
        else:
            self.t.frames(P.wl_macro_frames(macros))

    # -- settings -------------------------------------------------------------
    def set_config(self, cfg: P.Config) -> None:
        if self.wired:
            # The driver opens the config area with byte 2 = 1.
            self.t.session(P.Wired.CONFIG, P.config_record(cfg), b2=1)
        else:
            self.t.write(P.wl_frame(P.Wireless.CONFIG, P.config_record(cfg, wireless=True)))

    # -- status -----------------------------------------------------------------
    def battery(self) -> int | None:
        """Battery percentage (2.4 GHz only), or None."""
        if self.wired:
            return None
        r = self.t.write(P.wl_frame(P.Wireless.STATUS, b"\x01"))
        if r and r[0] == P.Wireless.STATUS and r[3]:
            return min(100, r[3])
        return None

    def power_status(self) -> tuple[int | None, bool]:
        """(battery %, charging). Over the cable the board is powered and charging, but the
        wired protocol has no battery query, so the level is unknown (None)."""
        if self.wired:
            return (None, True)
        return (self.battery(), False)

    def poll_event(self) -> tuple[str, int] | None:
        """Notifications: ('online'|'sleep'|'host', id)."""
        r = self.t.poll(5 if self.wired else 10)
        if not r or r[0] != 0x05:
            return None
        if r[1] == 0xA6:
            if r[2] == 0xFF and r[3] == 1:
                return ("online", 0)
            if r[2] == 0xFE and r[3] == 2:
                return ("sleep", 0)
            return None
        return ("host", r[2])

    # -- reset ----------------------------------------------------------------
    def reset(self, factory: bool = False) -> None:
        """What the official driver does: write the default tables back."""
        self.set_keymap({}, fn_layer=False)
        time.sleep(0.05)
        self.set_keymap({}, fn_layer=True)
        time.sleep(0.05)
        self.set_effect(P.Effect())
        self.set_config(P.Config())
        if factory:
            self.set_macros([])
