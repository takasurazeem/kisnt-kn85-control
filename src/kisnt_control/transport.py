"""HID transports for the wired and 2.4 GHz connections.

On Linux we use cython-hidapi's ``hidraw`` backend so the kernel keeps driving
the keyboard (the libusb backend would detach it). Elsewhere the default
``hid`` backend (Windows HID / macOS IOHIDManager) is used.
"""

from __future__ import annotations

import sys
import threading
import time
from dataclasses import dataclass

from . import protocol as P

if sys.platform.startswith("linux"):
    import hidraw as _hid  # type: ignore[import-not-found]
else:
    import hid as _hid  # type: ignore[import-not-found]

VID = 0x05AC
PID = 0x024F
ALT_IDS = [(0x05AC, 0x024F), (0x0C45, 0x8006), (0x0C45, 0xFEFE)]  # per the driver config

WIRED_PAGE = 0xFF13
DONGLE_PAGE, DONGLE_USAGE = 0xFF60, 0x61
# The receiver sends "keyboard online / asleep" and host-key notifications on a
# separate vendor collection of interface 2 (MI_02, page 0xFFFF), not on MI_03.
NOTIFY_PAGE, NOTIFY_IFACE = 0xFFFF, 2


class DeviceError(RuntimeError):
    pass


@dataclass
class Found:
    kind: str           # "wired" | "wireless"
    path: bytes
    product: str
    vid: int
    pid: int
    notify_path: bytes | None = None    # receiver only: where notifications arrive

    @property
    def label(self) -> str:
        return "USB cable" if self.kind == "wired" else "2.4 GHz receiver"


def _notify_path(infos: list[dict]) -> bytes | None:
    """The receiver's notification collection, if the backend exposes it."""
    for d in infos:
        if d.get("usage_page", 0) == NOTIFY_PAGE and "Receiver" in (d.get("product_string") or ""):
            return d["path"]
    if sys.platform.startswith("linux"):
        # hidraw has one node per interface and reports only its first usage page.
        for d in infos:
            if (d.get("interface_number", -1) == NOTIFY_IFACE
                    and "Receiver" in (d.get("product_string") or "")):
                return d["path"]
    return None


def find_devices() -> list[Found]:
    found: list[Found] = []
    seen: set[bytes] = set()
    for vid, pid in ALT_IDS:
        try:
            infos = _hid.enumerate(vid, pid)
        except Exception:  # pragma: no cover - backend specific
            continue
        notify = _notify_path(infos)
        for d in infos:
            page, usage, path = d.get("usage_page", 0), d.get("usage", 0), d["path"]
            product = d.get("product_string") or ""
            kind = None
            if page == WIRED_PAGE:
                kind = "wired"
            elif page == DONGLE_PAGE and usage == DONGLE_USAGE:
                kind = "wireless"
            elif page == 0 and not sys.platform.startswith("linux"):
                # Some backends do not report usage pages; fall back to the
                # interface numbers the driver uses (wired MI_02, dongle MI_03).
                iface = d.get("interface_number", -1)
                if "Receiver" in product and iface == 3:
                    kind = "wireless"
                elif "Receiver" not in product and iface == 2:
                    kind = "wired"
            if kind and path not in seen:
                seen.add(path)
                found.append(Found(kind, path, product, vid, pid,
                                   notify if kind == "wireless" else None))
    found.sort(key=lambda f: 0 if f.kind == "wired" else 1)
    return found


class _Base:
    kind = "?"

    def __init__(self, found: Found):
        self.found = found
        self.lock = threading.RLock()
        self.dev = _hid.device()
        try:
            self.dev.open_path(found.path)
        except Exception as e:  # pragma: no cover - hardware
            raise DeviceError(
                f"Could not open {found.label} ({found.path!r}): {e}. "
                "On Linux, install the udev rule from the README."
            ) from e

    def close(self) -> None:
        with self.lock:
            try:
                self.dev.close()
            except Exception:
                pass


class WiredTransport(_Base):
    """64-byte feature reports, acknowledged by reading the feature back."""

    kind = "wired"

    def __init__(self, found: Found, delay: float = 0.035):
        super().__init__(found)
        self.delay = delay

    def _set(self, pkt: bytes) -> None:
        n = self.dev.send_feature_report(b"\x00" + pkt)
        if n is None or n < 0:
            raise DeviceError("feature report write failed")

    def _get(self) -> bytes:
        r = bytes(self.dev.get_feature_report(0, P.PACKET + 1))
        # Some backends return the report ID first, some do not.
        if len(r) == P.PACKET + 1:
            r = r[1:]
        return r

    def command(self, pkt: bytes, ack: bool = True, delay: float | None = None,
                tries: int = 10) -> bytes | None:
        d = self.delay if delay is None else delay
        with self.lock:
            for attempt in range(tries):
                time.sleep(d)
                self._set(pkt)
                if not ack:
                    return None
                time.sleep(d)
                reply = self._get()
                st = P.wired_status(reply)
                if st == 0x01:
                    return reply
                if st == 0xFF:            # busy: resend
                    continue
                # Unexpected reply: give the firmware a moment and retry once.
                time.sleep(d)
            raise DeviceError(f"keyboard did not acknowledge command {pkt[:2].hex()}")

    def data(self, payload: bytes, delay: float | None = None) -> None:
        d = self.delay if delay is None else delay
        with self.lock:
            for pkt in P.pad_packets(payload):
                # Like the official driver: give the firmware time to finish
                # handling the previous packet *before* sending the next one.
                time.sleep(d)
                self._set(pkt)
            time.sleep(d)

    def poll(self, timeout_ms: int = 5) -> bytes | None:
        """Input reports on the vendor collection (key notifications)."""
        with self.lock:
            r = self.dev.read(P.PACKET + 1, timeout_ms)
        if not r:
            return None
        r = bytes(r)
        if len(r) == P.PACKET + 1 and r[0] == 0:
            r = r[1:]
        return r

    def read_packets(self, count: int, echo: bytes) -> bytes:
        """Read ``count`` data packets that follow an acknowledged read command."""
        out = bytearray()
        with self.lock:
            tries = 0
            while len(out) < count * P.PACKET and tries < count * 4:
                tries += 1
                time.sleep(0.003)
                pkt = self._get()
                if pkt[:2] == echo[:2]:          # the ack repeated: skip it
                    continue
                out += pkt[: P.PACKET]
        if len(out) < count * P.PACKET:
            raise DeviceError("short read from keyboard")
        return bytes(out)

    # ---- sessions ------------------------------------------------------
    def session(self, area: int, payload: bytes, *, begin: int = P.Wired.BEGIN,
                apply: bool = False, gap: float | None = None, b2: int = 0,
                attempts: int = 3) -> None:
        """Run a complete write session, retrying it as a whole if the
        keyboard reports the transfer incomplete (END answered with 0xFF)."""
        packets = P.pad_packets(payload)
        last: DeviceError | None = None
        with self.lock:
            for _ in range(attempts):
                try:
                    if begin is not None:
                        self.command(P.command(begin))
                    self.command(P.command(area, count=len(packets), b2=b2))
                    if gap:
                        time.sleep(gap)
                    self.data(payload)
                    if gap:
                        time.sleep(gap)
                    # A lost data packet leaves END busy forever: don't spin
                    # on it, restart the whole session instead.
                    self.command(P.command(P.Wired.END), tries=3)
                except DeviceError as e:
                    last = e
                    time.sleep(0.1)
                    continue
                if apply:
                    self.command(P.command(P.Wired.APPLY), ack=False)
                return
        raise last or DeviceError("write session failed")


class WirelessTransport(_Base):
    """32-byte output reports with a sum checksum; replies echo cmd/len/chunk."""

    kind = "wireless"

    def __init__(self, found: Found):
        super().__init__(found)
        self.notify = None
        if found.notify_path:
            try:
                n = _hid.device()
                n.open_path(found.notify_path)
                n.set_nonblocking(True)
                self.notify = n
            except Exception:  # pragma: no cover - hardware; fall back to MI_03 only
                self.notify = None

    def close(self) -> None:
        super().close()
        if self.notify is not None:
            try:
                self.notify.close()
            except Exception:
                pass
            self.notify = None

    def write(self, frame: bytes, want_reply: bool = True, timeout_ms: int = 20) -> bytes | None:
        with self.lock:
            n = self.dev.write(b"\x00" + frame)
            if n is None or n < 0:
                raise DeviceError("dongle write failed")
            if not want_reply:
                return None
            time.sleep(0.005)
            for _ in range(20):
                r = self.dev.read(P.WL_REPORT + 1, timeout_ms)
                if r:
                    r = bytes(r)
                    if len(r) == P.WL_REPORT + 1 and r[0] == 0:
                        r = r[1:]
                    if P.wl_reply_matches(frame, r):
                        return r
                time.sleep(0.01)
            return None

    def frames(self, frames: list[bytes], gap: float = 0.002) -> None:
        with self.lock:
            for f in frames:
                self.write(f)
                time.sleep(gap)

    def poll(self, timeout_ms: int = 10) -> bytes | None:
        if self.notify is not None:
            r = self.notify.read(64)        # non-blocking
            if r:
                return bytes(r)
        with self.lock:
            r = self.dev.read(P.WL_REPORT + 1, timeout_ms)
        if not r:
            return None
        r = bytes(r)
        if len(r) == P.WL_REPORT + 1 and r[0] == 0:
            r = r[1:]
        return r


def open_transport(found: Found) -> WiredTransport | WirelessTransport:
    return WiredTransport(found) if found.kind == "wired" else WirelessTransport(found)
