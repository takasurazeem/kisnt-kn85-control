"""Static key data: the KN85 physical layout plus HID usage name tables.

The KN85 layout (key index / LED index / geometry) comes from the layout file
shipped with the official Kisnt KN85 (Retro Beige) Windows driver. On this board
the firmware uses the same number for the keymap slot and the LED slot.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Key:
    label: str          # what is printed on the keycap
    usage: int          # default HID keyboard usage
    index: int          # firmware key / LED slot (0..143)
    row: int
    col: int
    x: int              # geometry in the driver's 800x300 coordinate space
    y: int
    w: int
    h: int

    @property
    def is_fn(self) -> bool:
        return self.usage == 0xAF


_RAW = [
    # (label, hid_usage, key_index, row, col, x, y, w, h)
    ("Esc", 0x29, 1, 0, 1, 48, 25, 35, 35),
    ("F1", 0x3A, 2, 0, 2, 130, 25, 35, 35),
    ("F2", 0x3B, 3, 0, 3, 171, 25, 35, 35),
    ("F3", 0x3C, 4, 0, 4, 212, 25, 35, 35),
    ("F4", 0x3D, 5, 0, 5, 253, 25, 35, 35),
    ("F5", 0x3E, 6, 0, 6, 313, 25, 35, 35),
    ("F6", 0x3F, 7, 0, 7, 353, 25, 35, 35),
    ("F7", 0x40, 8, 0, 8, 394, 25, 35, 35),
    ("F8", 0x41, 9, 0, 9, 435, 25, 35, 35),
    ("F9", 0x42, 10, 0, 10, 495, 25, 35, 35),
    ("F10", 0x43, 11, 0, 11, 536, 25, 35, 35),
    ("F11", 0x44, 12, 0, 12, 577, 25, 35, 35),
    ("F12", 0x45, 13, 0, 13, 618, 25, 35, 35),
    ("PrtSc", 0x46, 112, 0, 15, 673, 25, 35, 35),
    ("Pause", 0x48, 115, 0, 16, 716, 25, 35, 35),
    ("`", 0x35, 19, 1, 1, 48, 77, 35, 35),
    ("1", 0x1E, 20, 1, 2, 90, 77, 35, 35),
    ("2", 0x1F, 21, 1, 3, 130, 77, 35, 35),
    ("3", 0x20, 22, 1, 4, 171, 77, 35, 35),
    ("4", 0x21, 23, 1, 5, 212, 77, 35, 35),
    ("5", 0x22, 24, 1, 6, 253, 77, 35, 35),
    ("6", 0x23, 25, 1, 7, 293, 77, 35, 35),
    ("7", 0x24, 26, 1, 8, 333, 77, 35, 35),
    ("8", 0x25, 27, 1, 9, 374, 77, 35, 35),
    ("9", 0x26, 28, 1, 10, 414, 77, 35, 35),
    ("0", 0x27, 29, 1, 11, 454, 77, 35, 35),
    ("-", 0x2D, 30, 1, 12, 495, 77, 35, 35),
    ("=", 0x2E, 31, 1, 13, 536, 77, 35, 35),
    ("Backspace", 0x2A, 103, 1, 14, 577, 77, 76, 35),
    ("Ins", 0x49, 116, 1, 15, 673, 77, 35, 35),
    ("Home", 0x4A, 117, 1, 16, 716, 77, 35, 35),
    ("Tab", 0x2B, 37, 2, 1, 48, 120, 58, 35),
    ("Q", 0x14, 38, 2, 2, 111, 120, 35, 35),
    ("W", 0x1A, 39, 2, 3, 152, 120, 35, 35),
    ("E", 0x08, 40, 2, 4, 192, 120, 35, 35),
    ("R", 0x15, 41, 2, 5, 232, 120, 35, 35),
    ("T", 0x17, 42, 2, 6, 273, 120, 35, 35),
    ("Y", 0x1C, 43, 2, 7, 313, 120, 35, 35),
    ("U", 0x18, 44, 2, 8, 354, 120, 35, 35),
    ("I", 0x0C, 45, 2, 9, 394, 120, 35, 35),
    ("O", 0x12, 46, 2, 10, 436, 120, 35, 35),
    ("P", 0x13, 47, 2, 11, 476, 120, 35, 35),
    ("[", 0x2F, 48, 2, 12, 516, 120, 35, 35),
    ("]", 0x30, 49, 2, 13, 556, 120, 35, 35),
    ("\\", 0x31, 67, 2, 14, 596, 120, 57, 35),
    ("Del", 0x4C, 119, 2, 15, 673, 120, 35, 35),
    ("End", 0x4D, 120, 2, 16, 716, 120, 35, 35),
    ("Caps", 0x39, 55, 3, 1, 48, 158, 67, 35),
    ("A", 0x04, 56, 3, 2, 121, 158, 35, 35),
    ("S", 0x16, 57, 3, 3, 162, 158, 35, 35),
    ("D", 0x07, 58, 3, 4, 202, 158, 35, 35),
    ("F", 0x09, 59, 3, 5, 242, 158, 35, 35),
    ("G", 0x0A, 60, 3, 6, 283, 158, 35, 35),
    ("H", 0x0B, 61, 3, 7, 323, 158, 35, 35),
    ("J", 0x0D, 62, 3, 8, 363, 158, 35, 35),
    ("K", 0x0E, 63, 3, 9, 404, 158, 35, 35),
    ("L", 0x0F, 64, 3, 10, 445, 158, 35, 35),
    (";", 0x33, 65, 3, 11, 485, 158, 35, 35),
    ("'", 0x34, 66, 3, 12, 525, 158, 35, 35),
    ("Enter", 0x28, 85, 3, 14, 566, 158, 87, 35),
    ("PgUp", 0x4B, 118, 3, 15, 673, 158, 35, 35),
    ("PgDn", 0x4E, 121, 3, 16, 716, 158, 35, 35),
    ("Shift", 0xE1, 73, 4, 0, 48, 198, 89, 35),
    ("Z", 0x1D, 74, 4, 2, 142, 198, 35, 35),
    ("X", 0x1B, 75, 4, 3, 182, 198, 35, 35),
    ("C", 0x06, 76, 4, 4, 222, 198, 35, 35),
    ("V", 0x19, 77, 4, 5, 263, 198, 35, 35),
    ("B", 0x05, 78, 4, 6, 304, 198, 35, 35),
    ("N", 0x11, 79, 4, 7, 344, 198, 35, 35),
    ("M", 0x10, 80, 4, 8, 384, 198, 35, 35),
    (",", 0x36, 81, 4, 9, 424, 198, 35, 35),
    (".", 0x37, 82, 4, 10, 464, 198, 35, 35),
    ("/", 0x38, 83, 4, 11, 504, 198, 35, 35),
    ("Shift", 0xE5, 84, 4, 12, 546, 198, 107, 35),
    ("↑", 0x52, 101, 4, 15, 673, 208, 35, 35),
    ("Ctrl", 0xE0, 91, 5, 0, 48, 240, 48, 35),
    ("Win", 0xE3, 92, 5, 1, 100, 240, 48, 35),
    ("Alt", 0xE2, 93, 5, 2, 152, 240, 48, 35),
    ("Space", 0x2C, 94, 5, 6, 204, 240, 245, 35),
    ("Alt", 0xE6, 95, 5, 10, 454, 240, 48, 35),
    ("Fn", 0xAF, 96, 5, 11, 505, 240, 48, 35),
    ("Ctrl", 0xE4, 98, 5, 12, 557, 240, 48, 35),
    ("←", 0x50, 99, 5, 14, 632, 247, 35, 35),
    ("↓", 0x51, 100, 5, 15, 673, 247, 35, 35),
    ("→", 0x4F, 102, 5, 16, 716, 247, 35, 35),
]

KN85_KEYS: list[Key] = [Key(*row) for row in _RAW]
KEY_BY_INDEX: dict[int, Key] = {k.index: k for k in KN85_KEYS}

# Number of key/LED slots the firmware tables hold (576 bytes / 4).
SLOT_COUNT = 144


# --- HID keyboard usages (page 0x07) -------------------------------------

def _build_usage_names() -> dict[int, str]:
    names: dict[int, str] = {}
    for i, ch in enumerate("ABCDEFGHIJKLMNOPQRSTUVWXYZ"):
        names[0x04 + i] = ch
    for i, ch in enumerate("1234567890"):
        names[0x1E + i] = ch
    names.update({
        0x28: "Enter", 0x29: "Esc", 0x2A: "Backspace", 0x2B: "Tab",
        0x2C: "Space", 0x2D: "-", 0x2E: "=", 0x2F: "[", 0x30: "]",
        0x31: "\\", 0x32: "Non-US #", 0x33: ";", 0x34: "'", 0x35: "`",
        0x36: ",", 0x37: ".", 0x38: "/", 0x39: "Caps Lock",
    })
    for i in range(12):
        names[0x3A + i] = f"F{i + 1}"
    names.update({
        0x46: "Print Screen", 0x47: "Scroll Lock", 0x48: "Pause",
        0x49: "Insert", 0x4A: "Home", 0x4B: "Page Up", 0x4C: "Delete",
        0x4D: "End", 0x4E: "Page Down", 0x4F: "Right", 0x50: "Left",
        0x51: "Down", 0x52: "Up", 0x53: "Num Lock", 0x54: "Keypad /",
        0x55: "Keypad *", 0x56: "Keypad -", 0x57: "Keypad +",
        0x58: "Keypad Enter",
    })
    for i, ch in enumerate("1234567890"):
        names[0x59 + i] = f"Keypad {ch}"
    names.update({0x63: "Keypad .", 0x64: "Non-US \\", 0x65: "Menu"})
    for i in range(12):
        names[0x68 + i] = f"F{i + 13}"
    names.update({
        0xE0: "Left Ctrl", 0xE1: "Left Shift", 0xE2: "Left Alt",
        0xE3: "Left Win/Cmd", 0xE4: "Right Ctrl", 0xE5: "Right Shift",
        0xE6: "Right Alt", 0xE7: "Right Win/Cmd",
    })
    return names


USAGE_NAMES: dict[int, str] = _build_usage_names()

MODIFIER_BITS = {  # modifier usage -> bit in the HID modifier byte
    0xE0: 0x01, 0xE1: 0x02, 0xE2: 0x04, 0xE3: 0x08,
    0xE4: 0x10, 0xE5: 0x20, 0xE6: 0x40, 0xE7: 0x80,
}

MODIFIER_NAMES = [  # (bit, short name) in display order
    (0x01, "LCtrl"), (0x02, "LShift"), (0x04, "LAlt"), (0x08, "LWin"),
    (0x10, "RCtrl"), (0x20, "RShift"), (0x40, "RAlt"), (0x80, "RWin"),
]


def modifier_text(mask: int) -> str:
    return "+".join(name for bit, name in MODIFIER_NAMES if mask & bit)


# --- Consumer-page usages the driver offers (page 0x0C) ------------------

CONSUMER_USAGES: list[tuple[int, str]] = [
    (0x00CD, "Play / Pause"),
    (0x00B7, "Stop"),
    (0x00B6, "Previous track"),
    (0x00B5, "Next track"),
    (0x00E9, "Volume up"),
    (0x00EA, "Volume down"),
    (0x00E2, "Mute"),
    (0x0183, "Media player"),
    (0x018A, "Mail"),
    (0x0192, "Calculator"),
    (0x0194, "My computer / Files"),
    (0x0221, "Web search"),
    (0x0223, "Web home"),
    (0x0224, "Web back"),
    (0x0225, "Web forward"),
    (0x0226, "Web stop"),
    (0x0227, "Web refresh"),
    (0x022A, "Web favorites"),
    (0x006F, "Brightness up"),
    (0x0070, "Brightness down"),
]
CONSUMER_NAMES = dict(CONSUMER_USAGES)
