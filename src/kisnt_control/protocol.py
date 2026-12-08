"""Byte-level protocol for the Kisnt KN85 (HFD / SONIX based, VID 05AC PID 024F).

This module is pure: it only builds and parses byte strings, so it can be unit
tested without hardware. The layouts were recovered from the official Windows
driver (``DeviceDriver.exe`` 1.0.3.0).

Two transports exist:

* **Wired USB**: 64-byte *feature reports* on the vendor collection (usage page
  0xFF13). A write is a short "session":

      04 18                         begin
      04 <area> .. .. .. .. .. <n>  open an area; byte 8 = number of data packets
      <n x 64-byte data packets>    payload ends with AA 55
      04 02                         end
      04 F0                         apply (lighting / keymap only)

  Every command packet is acknowledged: reading the feature report back gives
  ``04 <area> 00 <status>`` where status 0x01 = OK and 0xFF = busy/retry.

* **2.4 GHz dongle**: 32-byte *output reports* on usage page 0xFF60. A frame is
  ``<cmd> <len> <chunk#> <data[28]> <checksum>`` and the checksum is the 8-bit
  sum of the preceding bytes. The data carried is the same payload as the wired
  command, cut into 28-byte chunks.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Iterable, Sequence

from .keys import MODIFIER_BITS, SLOT_COUNT

PACKET = 64            # wired feature report payload size
WL_DATA = 28           # wireless data bytes per frame
WL_REPORT = 32         # wireless output report payload size
TABLE_BYTES = SLOT_COUNT * 4   # 576: keymap / per-key RGB tables
TAIL = b"\xAA\x55"


# ---------------------------------------------------------------------------
# Command bytes
# ---------------------------------------------------------------------------

class Wired(IntEnum):
    END = 0x02
    KEYMAP_BASE = 0x11
    EFFECT = 0x13
    MACROS = 0x15
    CONFIG = 0x17
    BEGIN = 0x18
    BEGIN_MACROS = 0x19
    REALTIME = 0x20
    PERKEY = 0x23
    KEYMAP_FN = 0x27
    CLOCK = 0x28          # TFT models only; harmless on the KN85
    APPLY = 0xF0
    READ_PERKEY = 0xF5


class Wireless(IntEnum):
    KEYMAP_KEY_BASE = 0x03
    EFFECT = 0x05
    CONFIG = 0x07
    MACROS = 0x09
    MUSIC = 0x0B
    CLOCK = 0x0C
    KEYMAP_KEY_FN = 0x0D
    KEYMAP_BASE = 0x10
    KEYMAP_FN = 0x12
    PERKEY = 0x14
    WAKE = 0x1F
    STATUS = 0x20


# ---------------------------------------------------------------------------
# Lighting
# ---------------------------------------------------------------------------

# Capability flags (the driver's "config_func" column)
CAP_BRIGHTNESS = 0x01
CAP_SPEED = 0x02
CAP_DIR_LR = 0x04       # direction values 0 / 1
CAP_DIR_UD = 0x08       # direction values 2 / 3
CAP_COLOR = 0x10
CAP_COLORFUL = 0x20


@dataclass(frozen=True)
class EffectInfo:
    mode: int
    name: str
    caps: int

    def has(self, cap: int) -> bool:
        return bool(self.caps & cap)


EFFECTS: list[EffectInfo] = [
    EffectInfo(1, "Static", 0x31),
    EffectInfo(2, "Single On", 0x33),
    EffectInfo(3, "Single Off", 0x33),
    EffectInfo(4, "Glittering", 0x33),
    EffectInfo(5, "Fluttering", 0x33),
    EffectInfo(6, "Colourful", 0x03),
    EffectInfo(7, "Breath", 0x33),
    EffectInfo(8, "Spectrum", 0x03),
    EffectInfo(9, "Outward", 0x33),
    EffectInfo(10, "Scrolling", 0x3B),
    EffectInfo(11, "Rolling", 0x37),
    EffectInfo(12, "Rotating", 0x37),
    EffectInfo(13, "Explode", 0x33),
    EffectInfo(14, "Launch", 0x33),
    EffectInfo(15, "Ripples", 0x33),
    EffectInfo(16, "Flowing", 0x37),
    EffectInfo(17, "Pulsating", 0x33),
    EffectInfo(18, "Tilt", 0x37),
    EffectInfo(19, "Shuttle", 0x33),
    EffectInfo(0, "LED Off", 0x00),
]
EFFECT_BY_MODE = {e.mode: e for e in EFFECTS}
MODE_CUSTOM = 0x80       # per-key ("user") lighting
BRIGHTNESS_MAX = 5
SPEED_MAX = 5


@dataclass
class Effect:
    mode: int = 11
    color: tuple[int, int, int] = (255, 0, 0)
    colorful: bool = True        # rainbow instead of the single colour
    brightness: int = 5          # 0..5
    speed: int = 3               # 0..5
    direction: int = 0           # 0..3, see CAP_DIR_*


def effect_record(e: Effect) -> bytes:
    """The 16-byte lighting record shared by the wired and wireless paths."""
    rec = bytearray(16)
    rec[0] = e.mode & 0xFF
    if e.mode != 0:
        r, g, b = (max(0, min(255, int(c))) for c in e.color)
        rec[1], rec[2], rec[3] = r, g, b
        rec[8] = 1 if e.colorful else 0
        rec[9] = _clamp(e.brightness, 0, BRIGHTNESS_MAX)
        rec[10] = _clamp(e.speed, 0, SPEED_MAX)
        rec[11] = _clamp(e.direction, 0, 3)
    rec[14:16] = TAIL
    return bytes(rec)


def custom_mode_record(brightness: int) -> bytes:
    """Switch the board to per-key lighting at the given brightness."""
    rec = bytearray(16)
    rec[0] = MODE_CUSTOM
    rec[9] = _clamp(brightness, 0, BRIGHTNESS_MAX)
    rec[14:16] = TAIL
    return bytes(rec)


RGB = tuple[int, int, int]


def perkey_table(colors: dict[int, RGB]) -> bytes:
    """576-byte table of ``[slot, R, G, B]`` entries (slot = LED index)."""
    buf = bytearray(TABLE_BYTES)
    for slot in range(SLOT_COUNT):
        r, g, b = colors.get(slot, (0, 0, 0))
        buf[slot * 4: slot * 4 + 4] = bytes((slot, r & 0xFF, g & 0xFF, b & 0xFF))
    buf[-2:] = TAIL
    return bytes(buf)


def parse_perkey_table(data: bytes) -> dict[int, RGB]:
    out: dict[int, RGB] = {}
    for slot in range(min(SLOT_COUNT, len(data) // 4)):
        e = data[slot * 4: slot * 4 + 4]
        out[slot] = (e[1], e[2], e[3])
    return out


def realtime_frame(colors: dict[int, RGB], slots: Sequence[int]) -> bytes:
    """512-byte packed list of ``[slot, R, G, B]`` for live (host-driven) frames."""
    buf = bytearray(512)
    for i, slot in enumerate(list(slots)[:128]):
        r, g, b = colors.get(slot, (0, 0, 0))
        buf[i * 4: i * 4 + 4] = bytes((slot, r & 0xFF, g & 0xFF, b & 0xFF))
    return bytes(buf)


# ---------------------------------------------------------------------------
# Device settings
# ---------------------------------------------------------------------------

SLEEP_OPTIONS = ["Never", "1 minute", "5 minutes", "30 minutes"]
POWER_SAVER_SLEEP = 1           # "1 minute", the shortest timer the firmware offers


@dataclass
class Config:
    disable_win: bool = False
    disable_alt_f4: bool = False
    disable_alt_tab: bool = False
    fn_toggle: bool = False      # False = momentary Fn, True = toggle
    sleep: int = 0               # index into SLEEP_OPTIONS
    debounce: int = 1            # key response level 1..5


def config_record(c: Config, *, wireless: bool = False) -> bytes:
    """Config payload: 64 bytes (wired, tail at 62) or 16 (wireless, tail at 14)."""
    rec = bytearray(16 if wireless else PACKET)
    rec[0], rec[1] = 0x00, 0x01
    rec[2] = int(c.disable_win)
    rec[3] = int(c.disable_alt_f4)
    rec[4] = int(c.disable_alt_tab)
    rec[5] = int(c.fn_toggle)
    rec[6] = _clamp(c.sleep, 0, len(SLEEP_OPTIONS) - 1)
    rec[8] = _clamp(c.debounce, 1, 5)
    rec[-2:] = TAIL
    return bytes(rec)


# ---------------------------------------------------------------------------
# Key actions (keymap entries)
# ---------------------------------------------------------------------------

class MouseButton(IntEnum):
    LEFT = 0x01
    RIGHT = 0x02
    DOUBLE_CLICK = 0x03      # the driver's "double click"
    MIDDLE = 0x04
    BACK = 0x08              # button 4
    FORWARD = 0x10           # button 5


class MacroMode(IntEnum):
    ONCE = 0
    REPEAT = 1               # play ``count`` times
    TOGGLE = 2               # loop until the key is pressed again
    HOLD = 3                 # loop while held, stop on release
    CLICK = 4


@dataclass(frozen=True)
class KeyAction:
    """One keymap slot. ``kind`` is one of the constants below."""
    kind: str = "default"
    a: int = 0
    b: int = 0
    c: int = 0
    text: str = ""           # host actions: program path / URL / text

    # -- constructors ------------------------------------------------------
    @staticmethod
    def default() -> "KeyAction":
        return KeyAction("default")

    @staticmethod
    def disabled() -> "KeyAction":
        return KeyAction("disabled")

    @staticmethod
    def key(usage: int, mods: int = 0) -> "KeyAction":
        return KeyAction("key", usage, mods)

    @staticmethod
    def mouse(button: int) -> "KeyAction":
        return KeyAction("mouse", int(button))

    @staticmethod
    def wheel(up: bool) -> "KeyAction":
        return KeyAction("wheel", 1 if up else 0)

    @staticmethod
    def consumer(usage: int) -> "KeyAction":
        return KeyAction("consumer", usage)

    @staticmethod
    def macro(index: int, mode: int = MacroMode.ONCE, count: int = 1) -> "KeyAction":
        return KeyAction("macro", index, int(mode), count)

    @staticmethod
    def host(action_id: int, kind: str, payload: str) -> "KeyAction":
        """A key the PC app handles: ``kind`` is 'program', 'url' or 'text'."""
        return KeyAction("host", action_id, text=f"{kind}:{payload}")

    def encode(self) -> bytes:
        k = self.kind
        if k == "default":
            return b"\0\0\0\0"
        if k == "disabled":
            return bytes((0x05, 0x03, 0, 0))
        if k == "key":
            usage, mods = self.a & 0xFF, self.b & 0xFF
            if mods == 0 and usage in MODIFIER_BITS:
                return bytes((0x02, MODIFIER_BITS[usage], 0, 0))
            if usage in MODIFIER_BITS:          # modifier combined with modifiers
                return bytes((0x02, mods | MODIFIER_BITS[usage], 0, 0))
            return bytes((0x02, mods, usage, 0))
        if k == "mouse":
            return bytes((0x01, 0x01, self.a & 0xFF, 0))
        if k == "wheel":
            return bytes((0x01, 0x03, 0x01 if self.a else 0xFF, 0))
        if k == "consumer":
            return bytes((0x03, self.a & 0xFF, (self.a >> 8) & 0xFF, 0))
        if k == "macro":
            return bytes((0x06, self.a & 0xFF, self.b & 0xFF, _clamp(self.c, 1, 255)))
        if k == "host":
            return bytes((0x05, 0x02, self.a & 0xFF, 0))
        raise ValueError(f"unknown key action kind {k!r}")


def keymap_table(actions: dict[int, KeyAction]) -> bytes:
    """576-byte keymap for one layer, indexed by key slot."""
    buf = bytearray(TABLE_BYTES)
    for slot, act in actions.items():
        if 0 <= slot < SLOT_COUNT:
            buf[slot * 4: slot * 4 + 4] = act.encode()
    buf[-2:] = TAIL
    return bytes(buf)


# ---------------------------------------------------------------------------
# Macros
# ---------------------------------------------------------------------------

MACRO_SLOTS = 100
MACRO_TABLE = MACRO_SLOTS * 4      # offset table at the start of the blob
MACRO_BLOB_MAX = 0xE00
MIN_DELAY_MS = 10


@dataclass
class MacroEvent:
    """``kind``: 'key' (HID usage) or 'mouse' (MouseButton bit)."""
    kind: str
    code: int
    down: bool
    delay_ms: int = 10          # delay *after* this event


@dataclass
class Macro:
    name: str = "New macro"
    events: list[MacroEvent] = field(default_factory=list)


def _macro_actions(m: Macro) -> list[bytes]:
    out: list[bytes] = []
    for ev in m.events:
        if ev.kind == "key":
            out.append(bytes((0, 0, ev.code & 0xFF, 0xB0 if ev.down else 0x30)))
        elif ev.kind == "mouse":
            out.append(bytes((0, 0, ev.code & 0xFF, 0x90 if ev.down else 0x10)))
        else:
            raise ValueError(f"bad macro event kind {ev.kind!r}")
        d = max(MIN_DELAY_MS, min(0xFFFF, int(ev.delay_ms)))
        out.append(bytes((d & 0xFF, d >> 8, 0, 0x50)))
    return out


def macro_blob(macros: Sequence[Macro]) -> tuple[bytes, int]:
    """Return (blob, used_length). ``blob`` is not yet padded or tailed."""
    if len(macros) > MACRO_SLOTS:
        raise ValueError(f"at most {MACRO_SLOTS} macros")
    buf = bytearray(MACRO_BLOB_MAX)
    off = MACRO_TABLE
    for i, m in enumerate(macros):
        acts = _macro_actions(m)
        if not acts:
            buf[i * 4: i * 4 + 4] = b"\xFF\xFF\xFF\xFF"
            continue
        need = 8 + 4 * len(acts)
        if off + need + 2 > MACRO_BLOB_MAX:
            raise ValueError("macros do not fit in the keyboard's macro memory")
        buf[i * 4], buf[i * 4 + 1] = off & 0xFF, off >> 8
        buf[off], buf[off + 1] = len(acts) & 0xFF, len(acts) >> 8
        for j, a in enumerate(acts):
            buf[off + 8 + 4 * j: off + 12 + 4 * j] = a
        off += need
    return bytes(buf), off


def macro_wired_payload(macros: Sequence[Macro]) -> bytes:
    blob, used = macro_blob(macros)
    packets = used // PACKET + (1 if used % PACKET == 0 else 2)
    size = packets * PACKET
    if size > MACRO_BLOB_MAX:
        raise ValueError("macros do not fit in the keyboard's macro memory")
    out = bytearray(blob[:size])
    out[size - 2: size] = TAIL
    return bytes(out)


def macro_memory_used(macros: Sequence[Macro]) -> float:
    """Fraction of macro memory in use (0..1+)."""
    events = sum(len(m.events) for m in macros)
    return (events + len(macros)) * 8 / 0xA8C


# ---------------------------------------------------------------------------
# Wired packets
# ---------------------------------------------------------------------------

def command(area: int, *, count: int = 0, b2: int = 0) -> bytes:
    pkt = bytearray(PACKET)
    pkt[0], pkt[1] = 0x04, area & 0xFF
    pkt[2] = b2 & 0xFF
    pkt[8] = count & 0xFF
    return bytes(pkt)


def pad_packets(payload: bytes) -> list[bytes]:
    out = []
    for i in range(0, len(payload), PACKET):
        chunk = payload[i:i + PACKET]
        out.append(chunk + bytes(PACKET - len(chunk)))
    return out


def wired_status(reply: bytes) -> int | None:
    """Status byte of an ack (reply without report ID). 1 = OK, 0xFF = busy."""
    if len(reply) >= 4 and reply[0] == 0x04:
        return reply[3]
    return None


# ---------------------------------------------------------------------------
# Wireless frames
# ---------------------------------------------------------------------------

def wl_frame(cmd: int, data: bytes = b"", chunk: int = 0, length: int | None = None) -> bytes:
    """One 32-byte output report payload (without the report-ID byte)."""
    if len(data) > WL_DATA:
        raise ValueError("wireless frame data is limited to 28 bytes")
    f = bytearray(WL_REPORT)
    f[0] = cmd & 0xFF
    f[1] = (len(data) if length is None else length) & 0xFF
    f[2] = chunk & 0xFF
    f[3:3 + len(data)] = data
    f[31] = sum(f[:31]) & 0xFF        # report-ID 0 adds nothing to the sum
    return bytes(f)


def wl_table_frames(cmd: int, table: bytes) -> list[bytes]:
    """Split a 576-byte table: 20 x 28 bytes then 16 bytes (21 frames)."""
    frames = []
    for i in range(0, len(table), WL_DATA):
        frames.append(wl_frame(cmd, table[i:i + WL_DATA], chunk=i // WL_DATA))
    return frames


def wl_macro_frames(macros: Sequence[Macro]) -> list[bytes]:
    blob, used = macro_blob(macros)
    q, rem = divmod(used, WL_DATA)
    n = q + 1 + (1 if rem else 0)
    buf = bytearray(blob[: n * WL_DATA] + bytes(max(0, n * WL_DATA - len(blob))))
    buf[n * WL_DATA - 2: n * WL_DATA] = TAIL
    frames = []
    for i in range(n):
        ln = rem if i == n - 1 else WL_DATA
        frames.append(wl_frame(Wireless.MACROS, bytes(buf[i * WL_DATA:(i + 1) * WL_DATA]),
                               chunk=i, length=ln))
    return frames


def wl_music_frame(fore_mode: int, back_mode: int, amplitude: int, bands: Sequence[int]) -> bytes:
    """Compact music-rhythm frame (the dongle renders it). 21 band levels."""
    levels = bytes(max(0, min(255, int(v))) for v in list(bands)[:21])
    levels += bytes(21 - len(levels))
    data = bytes((0, fore_mode & 0xFF, back_mode & 0xFF, amplitude & 0xFF)) + levels
    f = bytearray(wl_frame(Wireless.MUSIC, data[1:], length=WL_DATA))
    return bytes(f)


def wl_reply_matches(sent: bytes, reply: bytes) -> bool:
    return len(reply) >= 3 and reply[:3] == sent[:3]


# ---------------------------------------------------------------------------

def _clamp(v: int, lo: int, hi: int) -> int:
    return max(lo, min(hi, int(v)))
