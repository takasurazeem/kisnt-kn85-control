"""Golden-byte tests derived from the official driver's code paths."""

from kisnt_control import protocol as P
from kisnt_control.keys import SLOT_COUNT


def test_command_packet():
    pkt = P.command(P.Wired.KEYMAP_FN, count=9)
    assert len(pkt) == 64
    assert pkt[:2] == b"\x04\x27" and pkt[8] == 9


def test_effect_record_layout():
    rec = P.effect_record(P.Effect(mode=7, color=(1, 2, 3), colorful=False,
                                   brightness=4, speed=2, direction=1))
    assert rec == bytes([7, 1, 2, 3, 0, 0, 0, 0, 0, 4, 2, 1, 0, 0, 0xAA, 0x55])


def test_effect_off_has_no_params():
    rec = P.effect_record(P.Effect(mode=0, brightness=5))
    assert rec[:14] == bytes(14) and rec[14:] == b"\xAA\x55"


def test_custom_mode_record():
    rec = P.custom_mode_record(3)
    assert rec[0] == 0x80 and rec[9] == 3 and rec[14:] == b"\xAA\x55"


def test_perkey_table_roundtrip():
    colors = {1: (255, 0, 0), 94: (0, 255, 0), 121: (1, 2, 3)}
    t = P.perkey_table(colors)
    assert len(t) == 576 and t[-2:] == b"\xAA\x55"
    assert t[4:8] == bytes([1, 255, 0, 0])
    back = P.parse_perkey_table(t)
    assert back[94] == (0, 255, 0) and back[121] == (1, 2, 3)


def test_config_record_wired_and_wireless():
    c = P.Config(disable_win=True, disable_alt_tab=True, fn_toggle=True, sleep=2, debounce=3)
    w = P.config_record(c)
    assert len(w) == 64 and w[:9] == bytes([0, 1, 1, 0, 1, 1, 2, 0, 3]) and w[62:] == b"\xAA\x55"
    wl = P.config_record(c, wireless=True)
    assert len(wl) == 16 and wl[:9] == w[:9] and wl[14:] == b"\xAA\x55"


def test_key_action_encodings():
    K = P.KeyAction
    assert K.default().encode() == b"\0\0\0\0"
    assert K.disabled().encode() == bytes([5, 3, 0, 0])
    assert K.key(0x04).encode() == bytes([2, 0, 0x04, 0])
    assert K.key(0x06, mods=0x01).encode() == bytes([2, 1, 0x06, 0])     # Ctrl+C
    assert K.key(0xE1).encode() == bytes([2, 0x02, 0, 0])               # Left Shift
    assert K.mouse(P.MouseButton.MIDDLE).encode() == bytes([1, 1, 4, 0])
    assert K.wheel(True).encode() == bytes([1, 3, 1, 0])
    assert K.wheel(False).encode() == bytes([1, 3, 0xFF, 0])
    assert K.consumer(0x0192).encode() == bytes([3, 0x92, 0x01, 0])     # calculator
    assert K.macro(2, P.MacroMode.REPEAT, 5).encode() == bytes([6, 2, 1, 5])
    assert K.host(7, "url", "x").encode() == bytes([5, 2, 7, 0])


def test_keymap_table():
    t = P.keymap_table({56: P.KeyAction.key(0x05)})
    assert len(t) == 576 and t[56 * 4: 56 * 4 + 4] == bytes([2, 0, 5, 0])
    assert t[-2:] == b"\xAA\x55"


def test_macro_blob_layout():
    m = P.Macro("x", [P.MacroEvent("key", 0x04, True, 5), P.MacroEvent("key", 0x04, False, 30)])
    payload = P.macro_wired_payload([m])
    # offset table: macro 0 at 0x190
    assert payload[0:4] == bytes([0x90, 0x01, 0, 0])
    # 4 actions: down, delay(min 10), up, delay(30)
    assert payload[0x190:0x192] == bytes([4, 0])
    acts = payload[0x198:0x198 + 16]
    assert acts == bytes([0, 0, 4, 0xB0, 10, 0, 0, 0x50, 0, 0, 4, 0x30, 30, 0, 0, 0x50])
    used = 0x190 + 8 + 16
    assert len(payload) == (used // 64 + 2) * 64 and payload[-2:] == b"\xAA\x55"


def test_empty_macro_slot_is_ff():
    blob, _ = P.macro_blob([P.Macro("empty", [])])
    assert blob[:4] == b"\xFF\xFF\xFF\xFF"


def test_wireless_frame_checksum():
    f = P.wl_frame(P.Wireless.STATUS, b"\x01")
    assert len(f) == 32 and f[:4] == bytes([0x20, 1, 0, 1])
    assert f[31] == (0x20 + 1 + 1) & 0xFF


def test_wireless_table_chunking():
    frames = P.wl_table_frames(P.Wireless.PERKEY, P.perkey_table({}))
    assert len(frames) == 21
    assert frames[0][:3] == bytes([0x14, 28, 0])
    assert frames[20][:3] == bytes([0x14, 16, 20])
    assert all(f[31] == sum(f[:31]) & 0xFF for f in frames)


def test_slot_count():
    assert SLOT_COUNT * 4 == 576
